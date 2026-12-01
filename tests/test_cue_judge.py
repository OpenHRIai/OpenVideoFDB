import json

import numpy as np
import pytest

from ovfdb.schema import Segment
from ovfdb.score import cue_judge as J
from ovfdb.score import lanes as L

IX = {n: i for i, n in enumerate(L.FEATURES)}
NETS = ("start", "sp-0.3", "sp+0.3", "endmid")


def _face(n=600, seed=0, yaw=None, iris=None):
    """A found face on every frame with small random head and eye movement."""
    rng = np.random.default_rng(seed)
    f = np.zeros((n, len(L.FEATURES)), np.float32)
    f[:, 0] = 1.0
    f[:, IX["head_yaw"]] = rng.normal(0, 2, n) if yaw is None else yaw
    f[:, IX["head_pitch"]] = rng.normal(0, 1, n)
    f[:, IX["iris_dx"]] = rng.normal(0, 0.02, n) if iris is None else iris
    f[:, IX["iris_dy"]] = rng.normal(0, 0.01, n)
    f[:, IX["jawOpen"]] = rng.uniform(0, 0.2, n)
    return f


def _judge(columns, hidden=4, seed=0, ctx=None):
    rng = np.random.default_rng(seed)
    F = len(columns)
    ctx = ctx or {"start": 30, "sp-0.3": 20, "sp+0.3": 20, "endmid": 20}
    net = lambda: J.Net(np.zeros(F, np.float32), np.ones(F, np.float32), rng.normal(0, 0.3, (hidden, F + 1)).astype(np.float32),
                        np.zeros(hidden, np.float32), rng.normal(0, 0.3, (3 * hidden, hidden)).astype(np.float32),
                        rng.normal(0, 0.3, (3 * hidden, hidden)).astype(np.float32), np.zeros(3 * hidden, np.float32),
                        np.zeros(3 * hidden, np.float32), rng.normal(0, 0.3, hidden).astype(np.float32), 0.0)
    return J.Judge(list(columns), np.ones(F, np.float32), ctx, {t: [net(), net()] for t in NETS}, {"reference": {}})


def test_judge_file_round_trip(tmp_path):
    cols = ["head_yaw", "head_motion", "gaze_angle"]
    j = _judge(cols)
    arrays = {}
    for task, nets in j.nets.items():
        for i, n in enumerate(nets):
            for k in ("mu", "sd", "w_in", "b_in", "w_ih", "w_hh", "b_ih", "b_hh", "w_out"):
                arrays[f"{task}/{i}/{k}"] = getattr(n, k)
            arrays[f"{task}/{i}/b_out"] = np.float32(n.b_out)
    meta = {"name": "t", "columns": cols, "scale": {c: 2.0 for c in cols}, "n_nets": {t: 2 for t in NETS}, "ctx": j.ctx, "reference": {}}
    np.savez(tmp_path / "j.npz", meta=np.array(json.dumps(meta)), **arrays)
    k = J.Judge.load(tmp_path / "j.npz")
    assert k.columns == cols and k.scale.tolist() == [2.0, 2.0, 2.0] and k.ctx == j.ctx
    x = np.random.default_rng(1).normal(size=(3, 20, 3)).astype(np.float32)
    assert np.allclose(k.nets["endmid"][1].logits(x), j.nets["endmid"][1].logits(x))


def test_network_matches_a_reference_gru_step():
    # one frame, hidden size 1: the GRU equations written out by hand
    n = J.Net(np.zeros(1, np.float32), np.ones(1, np.float32), np.array([[1.0, 0.5]], np.float32), np.zeros(1, np.float32),
              np.array([[0.3], [-0.2], [0.7]], np.float32), np.array([[0.1], [0.4], [-0.5]], np.float32),
              np.array([0.05, 0.0, -0.1], np.float32), np.array([0.0, 0.2, 0.3], np.float32), np.array([2.0], np.float32), 0.25)
    x = np.array([[[0.8]]], np.float32)
    h_in = max(0.8 * 1.0 + 1.0 * 0.5, 0.0)
    sg = lambda v: 1 / (1 + np.exp(-v))
    r, u = sg(0.3 * h_in + 0.05), sg(-0.2 * h_in + 0.2)
    c = np.tanh(0.7 * h_in - 0.1 + r * 0.3)
    assert n.logits(x)[0] == pytest.approx((1 - u) * c * 2.0 + 0.25, abs=1e-6)


def test_a_missing_face_is_a_flag_not_a_number():
    j = _judge(["head_yaw", "head_motion"])
    x = np.zeros((1, 20, 2), np.float32); y = x.copy(); y[0, 5:9] = np.nan
    a, b = j.nets["sp-0.3"][0].logits(x), j.nets["sp-0.3"][0].logits(y)
    assert np.isfinite(b).all() and a[0] != b[0]


def test_window_frames():
    j = _judge(["head_yaw"])
    track = np.arange(100, dtype=np.float32)[:, None]
    # a first sound at 6.0 s: 30 frames ending 0.4 s before it, frames 27 ... 56
    w, ok = j.windows(track, "start", [6.0 + J.DECISION_LAG_S["start"]])
    assert ok.all() and w[0, 0, 0] == 27 and w[0, -1, 0] == 56
    # a last sound at 6.0 s: the speaker window ends on the frame 0.3 s before it, frame 57
    w, ok = j.windows(track, "sp-0.3", [6.0 + J.DECISION_LAG_S["sp-0.3"]])
    assert ok.all() and w[0, -1, 0] == 57 and w[0, 0, 0] == 38
    w, ok = j.windows(track, "start", [1.0, 30.0])
    assert ok.tolist() == [False, False] and np.isnan(w[0, 0, 0]) and np.isnan(w[1, -1, 0])


def test_gaze_is_head_plus_eye_and_is_relative_to_the_listening_median():
    n = 600
    yaw = np.full(n, 10.0, np.float32); iris = np.full(n, 0.05, np.float32)
    yaw[300:] = 0.0; iris[300:] = 0.0                                    # second half: head and eyes elsewhere
    tr = J.add_motion(_face(n, yaw=yaw, iris=iris))
    listen = np.zeros(n, bool); listen[:300] = True
    g = J.gaze_columns(tr, listen, np.ones(n, bool))
    eye = np.degrees(np.arcsin(J.EYE_GAIN * 0.05))
    assert np.allclose(g["gaze_rel_yaw"][10:290], 0, atol=1e-3)           # on the partner while listening
    assert g["gaze_rel_yaw"][-1] == pytest.approx(-(10 + eye), abs=1e-3)  # gaze = head + eye, both moved away
    assert g["eye_rel_yaw"][-1] == pytest.approx(-eye, abs=1e-3) and g["head_angle"][-1] > 9.9


def test_a_blink_holds_the_last_gaze_for_half_a_second():
    n = 300
    f = _face(n, yaw=np.zeros(n, np.float32), iris=np.full(n, 0.03, np.float32))
    f[100:120, IX["eyeBlinkLeft"]] = 0.9; f[100:120, IX["iris_dx"]] = 0.3   # closed eyes: the iris position is noise
    g = J.gaze_columns(J.add_motion(f), None, np.ones(n, bool))
    assert np.allclose(g["gaze_rel_yaw"][100:105], g["gaze_rel_yaw"][99], atol=1e-3)
    assert np.isnan(g["gaze_rel_yaw"][110])                                # past the hold: unknown, not the noise


def test_features_centre_on_the_partys_own_silent_mean_and_use_the_fixed_scale():
    n = 600
    f = _face(n, yaw=np.where(np.arange(n) < 300, 4.0, 10.0).astype(np.float32))
    own = np.zeros(n, bool); own[300:] = True                             # silent with yaw 4, speaking with yaw 10
    j = _judge(["head_yaw"]); j.scale[:] = 2.0
    z = J.features(f, own, None, j)
    assert np.allclose(z[:300, 0], 0, atol=1e-4) and np.allclose(z[300:, 0], 3.0, atol=1e-4)
    f[50, 0] = 0.0
    assert np.isnan(J.features(f, own, None, j)[50, 0])


def test_utterances_join_gaps_under_0_64_s():
    assert J.utterances([(2.0, 6.0), (6.4, 9.0), (9.7, 11.0)]) == [(2.0, 9.0), (9.7, 11.0)]


def test_end_against_mid_turn_only_where_the_party_speaks_throughout_the_window():
    own = [Segment(2.0, 3.0), Segment(10.0, 16.0)]                        # the other answers both; only the second lasts 2.3 s
    ev = J.events(own, [Segment(3.5, 5.0), Segment(16.5, 18.0)], 30.0)
    assert ev.ends == [3.0, 16.0] and ev.ends_full == [16.0]
    assert len(ev.midturn) == 1 and 10.0 + J.FULL_WINDOW_S <= ev.midturn[0] <= 16.0 - J.MID_BEFORE_END_S + 1e-6
    assert J.asks(ev)["endmid"] == (ev.ends_full, ev.midturn) and J.asks(ev)["sp-0.3"][0] == ev.ends


def test_end_and_pause_follow_who_speaks_next_within_2_s():
    own = [Segment(2.0, 6.0), Segment(7.0, 9.0), Segment(20.0, 24.0)]     # resumes itself at 7.0; the other answers at 9.5
    other = [Segment(9.5, 12.0)]
    ev = J.events(own, other, 30.0)
    assert ev.pauses == [6.0] and ev.ends == [9.0]                        # nobody speaks within 2 s of 24.0: no event
    assert J.events(own, [Segment(11.5, 12.0)], 30.0).ends == []          # the other party answers after 2.5 s: no event
    assert ev.ends_full == [] and ev.midturn == []                        # the turn-ending utterance lasts 2.0 s: under 2.3 s
    assert J.events(own, [Segment(5.5, 6.5)], 30.0).ends == [6.0]         # the other party already speaking at the stop


def test_a_bid_is_matched_on_time_since_own_speech():
    # a long utterance at 12.0, 3.0 s after the party's last speech; a short one at 40.0, long after
    own = [Segment(5.0, 9.0), Segment(12.0, 15.0), Segment(40.0, 40.5)]
    ev = J.events(own, [], 60.0)
    assert [a for a, _ in ev.bids] == [5.0, 12.0] and [a for a, _ in ev.bids_short] == [40.0]
    t = dict(ev.bids)[12.0]                                               # its listening moment: also about 3 s after own speech
    last = max(b for b in (9.0, 15.0, 40.5) if b <= t)
    assert abs((t - last) - 3.0) <= J.MATCH_TOL_S + 1e-6
    assert not any(s.start - 1e-9 <= t <= s.end for s in own) and all(not (0 < s.start - t < J.LISTEN_MARGIN_S) for s in own)
    # no listening moment at the same time since speech: counted, not scored
    ev2 = J.events([Segment(5.0, 9.0), Segment(10.0, 13.0), Segment(14.0, 17.0), Segment(18.0, 21.0)], [], 21.5)
    assert ev2.unmatched_bids >= 1


def test_a_pause_is_still_silent_when_read_in_the_silence():
    own = [Segment(2.0, 6.0), Segment(6.4, 9.0), Segment(10.0, 13.0)]     # the 0.4 s gap is inside one utterance
    ev = J.events(own, [], 30.0)
    assert ev.pauses == [9.0] and J.asks(ev)["sp+0.3"][1] == [9.0]


def test_score_track_and_summary_shapes():
    j = _judge(["head_yaw", "head_motion", "gaze_angle", "jawOpen"])
    own = [Segment(8.0, 12.0), Segment(12.5, 15.0), Segment(30.0, 34.0)]
    other = [Segment(0.5, 7.0), Segment(16.0, 28.0)]
    clips = [J.score_track(_face(600, seed=s), own, other, j) for s in range(6)]
    q = clips[0]
    assert {"bid", "sp-0.3", "endmid"} <= {x["task"] for x in q} <= set(J.TASKS) and all(0 < x["p"] < 1 for x in q)
    assert any(x["y"] == 1 for x in q) and any(x["y"] == 0 for x in q)
    s = J.summarise(clips, j)
    assert set(s) == set(J.TASKS)
    assert s["bid"]["n_pos"] == sum(x["task"] == "bid" and x["y"] == 1 and x["scored"] for c in clips for x in c)
    assert s["bid"]["auc"] is None or 0 <= s["bid"]["lo"] <= s["bid"]["auc"] <= s["bid"]["hi"] <= 1
    assert "| run |" in J.table([{"run": "r", "tasks": s}])


def test_questions_without_a_face_are_not_scored():
    j = _judge(["head_yaw"])
    f = _face(600); f[:, 0] = 0.0
    q = J.score_track(f, [Segment(8.0, 12.0), Segment(30.0, 34.0)], [Segment(0.5, 7.0)], j)
    assert q and not any(x["scored"] for x in q)
    assert J.auc_with_interval([q], "bid")["n_pos"] == 0


def test_a_shifted_question_reads_other_frames():
    j = _judge(["head_yaw", "head_motion"])
    own = [Segment(8.0, 12.0), Segment(30.0, 34.0)]; other = [Segment(0.5, 7.0)]
    a = J.score_track(_face(600), own, other, j); b = J.score_track(_face(600), own, other, j, shift_s=-2.0)
    assert [x["t"] for x in a] == [x["t"] for x in b] and [x["p"] for x in a] != [x["p"] for x in b]
