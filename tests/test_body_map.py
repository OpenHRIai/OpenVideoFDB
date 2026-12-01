"""Channel map (`ovfdb.score.body_map`): a faceless body's joint angles as the face track the cue judge reads."""
from pathlib import Path

import numpy as np
import pytest

from ovfdb.schema import Segment
from ovfdb.score import body_map as B
from ovfdb.score import cue_judge as J
from ovfdb.score import lanes as L

IX = {c: i for i, c in enumerate(L.FEATURES)}
JUDGE = Path("data/models/cue_judge_candor_avatar4_v2.npz")


def test_g1_columns_follow_the_table():
    m = B.get("g1_turn_bend")
    turn = np.array([0.0, 10.0, -19.5]); bend = np.array([0.0, 5.0, 20.0])
    f = m.face_track({"waist_yaw_joint": turn, "waist_pitch_joint": bend})
    assert f.shape == (3, len(L.FEATURES)) and (f[:, IX["found"]] == 1).all()
    np.testing.assert_allclose(f[:, IX["head_yaw"]], turn, atol=1e-5)                  # native: degree for degree
    np.testing.assert_allclose(f[:, IX["iris_dx"]], 0)                                 # no eyes: gaze = head direction
    h = B.HUMAN["jawOpen"]
    np.testing.assert_allclose(f[:, IX["jawOpen"]], h["rest"] + np.array([0, 0.25, 1.0]) * h["rise"], atol=1e-6)
    np.testing.assert_allclose(f[:, IX["eyeBlinkLeft"]], B.HUMAN["eyeBlinkLeft"]["rest"], atol=1e-6)   # cannot blink


def test_a_bend_backwards_is_a_closed_mouth_and_missing_frames_are_no_face():
    m = B.get("g1_turn_bend")
    f = m.face_track({"waist_yaw_joint": np.zeros(2), "waist_pitch_joint": np.array([-4.0, 0.0])}, found=np.array([True, False]))
    assert f[0, IX["mouth_open"]] == pytest.approx(B.HUMAN["mouth_open"]["rest"])
    assert f[1, IX["found"]] == 0


def test_a_map_is_refused_when_it_is_incomplete_or_ill_formed():
    with pytest.raises(ValueError, match="needs full"):
        B.ChannelMap.from_dict({"body": "x", "columns": {"jawOpen": {"kind": "substituted", "source": "j"}}})
    with pytest.raises(ValueError, match="not a tracker column"):
        B.ChannelMap.from_dict({"body": "x", "columns": {"antenna": {"kind": "rest"}}})
    head_only = B.ChannelMap.from_dict({"body": "x", "columns": {"head_yaw": {"kind": "native", "source": "j"}}})
    with pytest.raises(ValueError, match="does not fill"):
        head_only.check_judge(["head_yaw", "jawOpen"])
    with pytest.raises(KeyError):
        B.get("g1_turn_bend").face_track({"waist_yaw_joint": np.zeros(3)})


def test_the_record_says_how_each_column_was_filled():
    d = B.get("g1_turn_bend").describe()
    assert d["columns"]["head_yaw"]["kind"] == "native" and d["columns"]["jawOpen"]["kind"] == "substituted"
    assert d["columns"]["jawOpen"]["full_deg"] == 20.0 and d["columns"]["eye_open"]["kind"] == "rest"


@pytest.mark.skipif(not JUDGE.exists(), reason="judge file not present")
def test_the_full_judge_scores_a_g1_track_and_separates_a_shown_bid_from_none():
    """A synthetic G1 that turns away and bends before each utterance, against one that never moves: the judge must
    run unchanged on the mapped track, and the moving body must score above the still one on the bid."""
    judge = J.Judge.load(JUDGE)
    m = B.get("g1_turn_bend")
    m.check_judge(list(judge.columns))
    n = 120 * B.HZ
    own = [Segment(start=s, end=s + 4.0) for s in range(10, 110, 12)]
    other = [Segment(start=s.end + 1.0, end=s.end + 6.5) for s in own]
    t = np.arange(n) / B.HZ
    turn = np.zeros(n); bend = np.zeros(n)
    for s in own:                                             # look away from 0.8 s before the first sound, back at the end
        turn += 19.5 * np.clip((t - (s.start - 0.8)) / 0.5, 0, 1) * np.clip((s.end - t) / 0.5, 0, 1)
        bend += 10.0 * np.clip((t - (s.start - 1.2)) / 0.8, 0, 1) * np.clip((s.start + 0.3 - t) / 0.3, 0, 1)
    moving = J.score_track(m.face_track({"waist_yaw_joint": turn, "waist_pitch_joint": bend}), own, other, judge)
    still = J.score_track(m.face_track({"waist_yaw_joint": np.zeros(n), "waist_pitch_joint": np.zeros(n)}), own, other, judge)

    def bid_auc(qs):
        p = [q["p"] for q in qs if q["task"] == "bid" and q["scored"] and q["y"] == 1]
        q0 = [q["p"] for q in qs if q["task"] == "bid" and q["scored"] and q["y"] == 0]
        assert p and q0
        return float(np.mean([[a > b for b in q0] for a in p]) + 0.5 * np.mean([[a == b for b in q0] for a in p]))

    assert bid_auc(still) == pytest.approx(0.5, abs=0.05)
    assert bid_auc(moving) > 0.8
