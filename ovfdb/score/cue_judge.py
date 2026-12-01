"""Cue judge (WS10): does an agent's face show its turn-taking intentions as a person's face does?

The judge is a set of small recurrent networks trained on people in conversation. Each reads a few seconds of one
party's face track (10 frames per second) and answers one yes/no question about that party:

    start     is this party about to start speaking? (its bid)  (window ends 0.4 s before its first sound)
    sp-0.3    is it about to end its turn, or only to pause?    (window ends 0.3 s before it stops)
    sp+0.3    the same question 0.3 s into the silence
    endmid    is it about to end its turn, or will it keep talking?

An agent is scored from its **output video**, through the face tracker that produced the training tracks
(`ovfdb.score.lanes`), and from its **output audio**, which says when it actually started and stopped. Nothing is
read from the agent's internal state, so any agent that produces a video can be scored. The score for a question is
the AUC between the judge's probabilities at the agent's true events and at its matched non-events: 0.5 means that
the face shows nothing a viewer could use, and people score 0.66 to 0.80 (`results/cues_nvidia_generation.md`).

This module is numpy-only. It holds (1) the features, built from a face track exactly as for the training data,
(2) the networks' forward pass, (3) the events, and (4) the per-run scoring behind `ovfdb score-cues`.

Judge file: an `.npz` written by the training repository (`cue_agent_score.py export-ovfdb`), holding the input
columns, one fixed scale per column, and for each question three networks whose logits are averaged. The licence of
a judge file follows its training data and is stored in the file (`meta["licence"]`).

Conventions: times in seconds from clip start; frame ``i`` covers ``[i / 10, (i + 1) / 10)``; yaw is positive towards
image right and pitch positive downwards, as the tracker gives them; a NaN row means no face in that frame.
"""

from __future__ import annotations

import json
import logging
import math
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ovfdb.schema import Segment
from ovfdb.score import cues
from ovfdb.score import lanes as L

log = logging.getLogger(__name__)

HZ = 10
#: the questions, in report order -> the network that answers each
TASKS = ("bid", "bid_short", "sp-0.3", "sp+0.3", "endmid")
#: a judge file trained under these event rules has a network of its own for the short bid; an older one answers both bids with one
NET_OF = {"bid": "start", "bid_short": "start_short", "sp-0.3": "sp-0.3", "sp+0.3": "sp+0.3", "endmid": "endmid"}
NET_FALLBACK = {"start_short": "start"}
QUESTION = {"bid": "bid before a long utterance, against matched listening", "bid_short": "bid before a short utterance, against matched listening",
            "sp-0.3": "turn end against pause, 0.3 s before the stop", "sp+0.3": "turn end against pause, 0.3 s into the silence",
            "endmid": "turn end against mid-turn"}
#: a listener task's window ends this many frames before the decision time; a speaker task's ends on it
END_OFFSET = {"start": 1, "start_short": 1, "sp-0.3": 0, "endmid": 0, "sp+0.3": 0}
#: decision time minus the event (first sound for ``start``, last sound for the others), seconds
DECISION_LAG_S = {"start": -0.3, "start_short": -0.3, "sp-0.3": -0.3, "endmid": -0.3, "sp+0.3": 0.3}

MOTION = ["d_head_yaw", "d_head_pitch", "d_head_roll", "d_iris_dx", "d_iris_dy", "head_motion", "gaze_motion"]
GAZE = ["gaze_rel_yaw", "gaze_rel_pitch", "eye_rel_yaw", "eye_rel_pitch", "gaze_angle", "head_angle", "d_gaze_yaw", "d_gaze_pitch",
        "gaze_motion_deg"]
#: sine of the eye's angle in the head per eye width of iris offset (Columbia Gaze Data Set, 56 people, per-person
#: quartiles 2.89 to 3.56; `plans/WS10-cue-judge.md` §5)
EYE_GAIN = 3.2
BLINK_MAX = 0.4          #: a frame with either blink score at or above this has no usable iris position
HOLD_FRAMES = 5          #: such a frame takes the last open-eye gaze from at most this many frames back
SMOOTH = 3               #: the gaze direction is the mean of the frame and the two before it
MIN_LISTEN = 200         #: listening frames needed to place the partner direction; else the non-speaking frames
MIN_QUIET = 100          #: non-speaking frames needed for the party's own mean; else every frame
# Event rules. Each value is taken from what people do on Seamless Interaction and CANDOR (the training repository's
# `cue_event_rules.py`; summary in `docs/protocol.md` section 11), not from any model the judge scores. The
# action-token experiments (dualplex) use the same utterance rule and a 3 s horizon.
JOIN_S = 0.64            #: voiced regions of one party closer than this are one utterance. People: the mouth has closed
                         #: during the silence before half of the starts once the silence reaches 0.64 to 0.8 s (both
                         #: corpora), so from here a start has, more often than not, its own run-up. A gradual change.
LONG_S = 1.0             #: an utterance of at least this length is long, else short. A convention: in people the lead of
                         #: the mouth grows smoothly with the length of what follows, and nothing marks 1 s.
END_HORIZON_S = 2.0      #: an utterance end is an event only if someone speaks again within this time. People: someone
                         #: has spoken within 2 s after 95 to 97 % of stops, and beyond 2 s who speaks first is a coin flip.
FULL_WINDOW_S = 2.3      #: turn end against mid-turn is asked only where the party's utterance began at least this long
                         #: before the moment, so that the party speaks throughout the 2 s window ending 0.3 s before
                         #: it. Otherwise the window of a short utterance's end holds the silence before it, and the
                         #: mouth answers the question without any end cue.
MID_BEFORE_END_S = 1.0   #: a mid-turn moment has at least this much of its utterance still to come
FIRST_ONSET_S = 1.0      #: utterances starting earlier in the clip than this are not events
LISTEN_MARGIN_S = 1.5    #: a listening moment has no own utterance starting within this time after it
MATCH_TOL_S = 0.3        #: a bid's listening moment has the same time since the party's last speech, within this
MIN_FACE_SHARE = 0.5     #: a question is scored when at least this share of its window has a face


# --- judge file -----------------------------------------------------------------------------------------------------

@dataclass
class Net:
    """One network: per-frame linear layer on the features plus a presence flag, one GRU layer, last state -> logit."""
    mu: np.ndarray
    sd: np.ndarray
    w_in: np.ndarray
    b_in: np.ndarray
    w_ih: np.ndarray
    w_hh: np.ndarray
    b_ih: np.ndarray
    b_hh: np.ndarray
    w_out: np.ndarray
    b_out: float

    def logits(self, x: np.ndarray) -> np.ndarray:
        """(n, ctx, F) windows, NaN = no face -> (n,) logits."""
        pres = np.isfinite(x[..., :1]).astype(np.float32)
        z = np.nan_to_num((x - self.mu) / self.sd, nan=0.0, posinf=0.0, neginf=0.0)
        h_in = np.maximum(np.concatenate([z, pres], -1) @ self.w_in.T + self.b_in, 0.0)
        H = self.w_hh.shape[1]
        h = np.zeros((x.shape[0], H), np.float32)
        for t in range(x.shape[1]):
            gi = h_in[:, t] @ self.w_ih.T + self.b_ih
            gh = h @ self.w_hh.T + self.b_hh
            r = _sigmoid(gi[:, :H] + gh[:, :H])
            u = _sigmoid(gi[:, H: 2 * H] + gh[:, H: 2 * H])
            n = np.tanh(gi[:, 2 * H:] + r * gh[:, 2 * H:])
            h = (1 - u) * n + u * h
        return h @ self.w_out + self.b_out


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


@dataclass
class Judge:
    columns: list[str]
    scale: np.ndarray                                 # (F,) one divisor per column, the same for everybody
    ctx: dict[str, int]                               # frames in each task's window
    nets: dict[str, list[Net]]
    meta: dict = field(default_factory=dict)          # corpus, licence, per-task human reference, ...

    @classmethod
    def load(cls, path: str | Path) -> Judge:
        with np.load(Path(path), allow_pickle=False) as z:
            meta = json.loads(str(z["meta"]))
            nets = {}
            for task, n in meta["n_nets"].items():
                nets[task] = [Net(*[z[f"{task}/{i}/{k}"] for k in ("mu", "sd", "w_in", "b_in", "w_ih", "w_hh", "b_ih", "b_hh", "w_out")],
                                  float(z[f"{task}/{i}/b_out"])) for i in range(n)]
            return cls(list(meta["columns"]), np.array([meta["scale"][c] for c in meta["columns"]], np.float32),
                       {t: int(c) for t, c in meta["ctx"].items()}, nets, meta)

    def net_of(self, task: str) -> str:
        """The network that answers a question in this judge file."""
        net = NET_OF.get(task, task)
        return net if net in self.nets else NET_FALLBACK.get(net, net)

    def last_frame(self, task: str, decision_s: float) -> int:
        return math.floor(decision_s * HZ + 1e-9) - END_OFFSET[task]

    def windows(self, track: np.ndarray, task: str, decision_s) -> tuple[np.ndarray, np.ndarray]:
        """(T, F) features and decision times -> ((n, ctx, F) windows, (n,) the whole window lies inside the track)."""
        last = np.array([self.last_frame(task, float(t)) for t in np.atleast_1d(decision_s)], int)
        idx = last[:, None] - np.arange(self.ctx[task] - 1, -1, -1)[None, :]
        inside = (idx >= 0) & (idx < len(track))
        w = track[np.clip(idx, 0, len(track) - 1)].astype(np.float32)
        w[~inside] = np.nan
        return w, inside.all(1)

    def probabilities(self, track: np.ndarray, task: str, event_s) -> tuple[np.ndarray, np.ndarray]:
        """The judge's probability at each event (the first sound for ``start``, the last sound otherwise), with the
        question asked at the task's own lead before or after it; and which windows lie inside the track."""
        w, ok = self.windows(track, task, np.atleast_1d(np.asarray(event_s, float)) + DECISION_LAG_S[task])
        if not len(w):
            return np.zeros(0), ok
        return _sigmoid(np.mean([n.logits(w) for n in self.nets[task]], 0)), ok


# --- features -------------------------------------------------------------------------------------------------------

def speaking_mask(regions, n: int) -> np.ndarray:
    m = np.zeros(n, bool)
    for a, b in regions or []:
        m[max(int(np.floor(a * HZ)), 0): min(int(np.ceil(b * HZ)), n)] = True
    return m


def add_motion(face: np.ndarray) -> np.ndarray:
    """Tracker rows (T, len(lanes.FEATURES)) -> the same with NaN where no face, plus the frame-to-frame changes of the
    head angles and the iris offset and the lengths of those two changes (``MOTION``)."""
    f = face.astype(np.float64)
    f[f[:, 0] < 0.5, 1:] = np.nan
    ix = {n: i for i, n in enumerate(L.FEATURES)}
    ang = f[:, [ix["head_yaw"], ix["head_pitch"], ix["head_roll"]]]
    iris = f[:, [ix["iris_dx"], ix["iris_dy"]]]
    d_ang = np.diff(ang, axis=0, prepend=ang[:1]); d_ir = np.diff(iris, axis=0, prepend=iris[:1])
    motion = np.concatenate([d_ang, d_ir, np.linalg.norm(d_ang, axis=1, keepdims=True), np.linalg.norm(d_ir, axis=1, keepdims=True)], 1)
    return np.concatenate([f, motion], 1).astype(np.float32)


def _causal_mean(x: np.ndarray, n: int = SMOOTH) -> np.ndarray:
    ok = np.isfinite(x); v = np.where(ok, x, 0.0)
    cs, cn = np.cumsum(v, 0), np.cumsum(ok, 0)
    s, k = cs.copy(), cn.copy().astype(float)
    s[n:] -= cs[:-n]; k[n:] -= cn[:-n]
    with np.errstate(all="ignore"):
        return np.where(k > 0, s / k, np.nan)


def _hold_last(x: np.ndarray, limit: int = HOLD_FRAMES) -> np.ndarray:
    out = x.copy()
    age = np.zeros(x.shape[1], int)
    for t in range(1, len(out)):
        bad = ~np.isfinite(out[t])
        age = np.where(bad, age + 1, 0)
        fill = bad & (age <= limit) & np.isfinite(out[t - 1])
        out[t, fill] = out[t - 1, fill]
    return out


def gaze_columns(tr: np.ndarray, listen: np.ndarray | None, quiet: np.ndarray | None) -> dict[str, np.ndarray]:
    """The gaze inputs in degrees from one party's track with motion (``add_motion``).

    The tracker's iris offset is the eye's angle in the head: eye = asin(EYE_GAIN * offset), and gaze = head + eye.
    The partner direction is the party's median gaze over its listening frames (``listen``: the other party speaks
    and this one does not), or over its non-speaking frames (``quiet``) when it listens for under 20 s. Columns:
    gaze and eye-in-head relative to the partner direction, the angle between gaze (or head) and that direction,
    and the change of the gaze per frame."""
    ix = {n: i for i, n in enumerate(L.FEATURES)}
    tr = tr.astype(np.float64)
    head = tr[:, [ix["head_yaw"], ix["head_pitch"]]]
    iris = tr[:, [ix["iris_dx"], ix["iris_dy"]]]
    with np.errstate(all="ignore"):
        gaze = head + np.degrees(np.arcsin(np.clip(EYE_GAIN * iris, -1, 1)))
    blink = np.nan_to_num(np.maximum(tr[:, ix["eyeBlinkLeft"]], tr[:, ix["eyeBlinkRight"]]), nan=1.0) >= BLINK_MAX
    found = np.isfinite(head).all(1)
    gaze[blink | ~found] = np.nan
    gaze = _hold_last(gaze); gaze[~found] = np.nan
    gaze = _causal_mean(gaze); gaze[~found] = np.nan
    ok = np.isfinite(gaze).all(1)
    ref = ok & listen[: len(tr)] if listen is not None else np.zeros(len(tr), bool)
    if ref.sum() < MIN_LISTEN:
        ref = ok & quiet[: len(tr)] if quiet is not None else ok
    if ref.sum() < 100:
        ref = ok
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        g0, h0 = (np.nanmedian(gaze[ref], 0), np.nanmedian(head[ref], 0)) if ref.any() else (np.zeros(2), np.zeros(2))
    g_rel, h_rel = gaze - g0, head - h0
    d = np.diff(gaze, axis=0, prepend=gaze[:1])
    return {"gaze_rel_yaw": g_rel[:, 0], "gaze_rel_pitch": g_rel[:, 1], "eye_rel_yaw": g_rel[:, 0] - h_rel[:, 0], "eye_rel_pitch": g_rel[:, 1] - h_rel[:, 1],
            "gaze_angle": np.hypot(g_rel[:, 0], g_rel[:, 1]), "head_angle": np.hypot(h_rel[:, 0], h_rel[:, 1]),
            "d_gaze_yaw": d[:, 0], "d_gaze_pitch": d[:, 1], "gaze_motion_deg": np.hypot(d[:, 0], d[:, 1])}


def features(face: np.ndarray, own: np.ndarray, other: np.ndarray | None, judge: Judge) -> np.ndarray:
    """One party's tracker rows and the two speaking masks -> (T, F) judge inputs.

    Tracker and motion columns: the value minus the party's own mean over its non-speaking frames of this clip,
    divided by the judge's fixed scale. Gaze columns: degrees divided by the fixed scale (they are already relative
    to the partner direction)."""
    tr = add_motion(face)
    n = len(tr); own = own[:n]; quiet = ~own
    names = L.FEATURES + MOTION
    ref = tr if quiet.sum() < MIN_QUIET else tr[quiet]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)             # a column with no face at all: its mean is taken as 0
        mu = np.nan_to_num(np.nanmean(ref, axis=0))
    gz = gaze_columns(tr, (other[:n] & ~own) if other is not None else None, quiet) if any(c in GAZE for c in judge.columns) else {}
    out = np.empty((n, len(judge.columns)), np.float32)
    for k, c in enumerate(judge.columns):
        if c in gz:
            out[:, k] = gz[c] / judge.scale[k]
        else:
            i = names.index(c)
            out[:, k] = (tr[:, i].astype(np.float64) - mu[i]) / judge.scale[k]
    return out


# --- events ---------------------------------------------------------------------------------------------------------

def utterances(regions: list[tuple[float, float]], join: float = JOIN_S) -> list[tuple[float, float]]:
    """Voiced regions of one party joined across its own gaps shorter than ``join`` (overlapping regions always)."""
    out: list[list[float]] = []
    for a, b in sorted(regions):
        if out and a - out[-1][1] < max(join, 1e-9):
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


@dataclass
class Events:
    """The moments of one party in one clip. Every list holds times in seconds; pairs are (true event, non-event)."""
    bids: list[tuple[float, float]] = field(default_factory=list)        # (onset of a long utterance, matched listening moment)
    bids_short: list[tuple[float, float]] = field(default_factory=list)  # the same before a short utterance
    unmatched_bids: int = 0                                              # onsets with no matched listening moment in the clip
    ends: list[float] = field(default_factory=list)                      # utterance ends after which the other party speaks next
    pauses: list[float] = field(default_factory=list)                    # utterance ends after which this party resumes first
    ends_full: list[float] = field(default_factory=list)                 # the ends whose utterance fills the speaker window
    midturn: list[float] = field(default_factory=list)                   # one moment inside its own speech per such end


def events(own: list[Segment], other: list[Segment] | None, clip_end: float, seed: int = 0) -> Events:
    """The moments the questions are asked at, from the two parties' voiced regions.

    **Bid.** The onset of an utterance: its first sound, after at least JOIN_S of the party's own silence, whatever
    the other party is doing. Long and short utterances are separate questions. The judge's window reaches 3.4 s
    back, further than that silence, so the window of most onsets holds the party's own earlier speech; a party that
    spoke two seconds ago is also likelier to speak again. Each onset is therefore compared with a listening moment
    of the same clip at the **same time since the party's last speech** (within MATCH_TOL_S; both beyond the window
    counts as the same), with no own utterance starting in the next LISTEN_MARGIN_S. What separates the two is then
    the run-up to speech and not the party's speech history. Onsets without such a moment are counted and left out.

    **Turn end and pause.** At an utterance's last sound: a turn end if the other party speaks next (or is speaking),
    a pause if this party resumes first; only when someone speaks within END_HORIZON_S (2 s). A pause lasts at least
    JOIN_S by construction, so the question read 0.3 s into the silence always reads a silent party.

    **Turn end against mid-turn.** Asked only at the turn ends of utterances of at least FULL_WINDOW_S
    (``ends_full``), against one moment each inside the party's own utterances, at least FULL_WINDOW_S after the
    utterance began and MID_BEFORE_END_S before it ends: the party speaks throughout both windows, and what differs
    is whether it is about to stop."""
    rng = np.random.default_rng(seed)
    U = utterances([(s.start, s.end) for s in own])
    Y = utterances([(s.start, s.end) for s in other or []], join=0.0)
    starts = np.array([a for a, _ in U]); ends = np.array([b for _, b in U])
    ys = np.array([a for a, _ in Y]); ye = np.array([b for _, b in Y])
    ev = Events()
    if not len(U):
        return ev
    window = 3.4                                                          # the bid question's reach before the first sound
    # listening moments on a 0.1 s grid: outside the party's utterances, with no own utterance starting soon after
    t = np.arange(FIRST_ONSET_S, clip_end - 0.1, 0.1)
    i = np.searchsorted(starts, t + 1e-9, side="right") - 1
    inside = (i >= 0) & (t <= ends[np.clip(i, 0, None)] + 1e-9)
    j = np.searchsorted(starts, t, side="right")
    nxt = np.where(j < len(starts), starts[np.clip(j, 0, len(starts) - 1)], np.inf)
    keep = ~inside & ~(nxt - t < LISTEN_MARGIN_S)
    k = np.searchsorted(ends, t + 1e-9, side="right") - 1
    since = np.where(k >= 0, t - ends[np.clip(k, 0, None)], np.inf)
    cand_t, cand_since = t[keep], since[keep]
    far = cand_since >= window
    for a, b in U:
        if a < FIRST_ONSET_S:
            continue
        kk = np.searchsorted(ends, a - 1e-6 + 1e-9, side="right") - 1
        tau = float(a - 1e-6 - ends[kk]) if kk >= 0 else float("inf")
        with np.errstate(invalid="ignore"):                              # both beyond any speech: inf - inf
            ok = cand_t[(far & (tau >= window)) | (np.abs(cand_since - tau) <= MATCH_TOL_S)]
        if not len(ok):
            ev.unmatched_bids += 1
            continue
        (ev.bids if b - a >= LONG_S else ev.bids_short).append((round(a, 3), round(float(rng.choice(ok)), 3)))
    for n, (a, b) in enumerate(U):
        nx = U[n + 1][0] if n + 1 < len(U) else float("inf")
        q = np.searchsorted(ys, b, side="left") - 1                      # the other party's last region that began before this stop
        talking = bool(q >= 0 and b <= ye[q] + 0.02)
        r = np.searchsorted(ys, b, side="left")
        ny = b if talking else (float(ys[r]) if r < len(ys) else float("inf"))
        if min(nx, ny) - b <= END_HORIZON_S and b - a > 0.16:
            (ev.ends if ny <= nx else ev.pauses).append(round(b, 3))
    starts = {round(b, 3): a for a, b in U}
    ev.ends_full = [e for e in ev.ends if e - starts[e] >= FULL_WINDOW_S]
    mid = [m for a, b in U for m in np.arange(a + FULL_WINDOW_S, b - MID_BEFORE_END_S + 1e-9, 0.1)]
    if mid and ev.ends_full:
        ev.midturn = sorted(round(float(m), 3) for m in rng.choice(mid, size=len(ev.ends_full), replace=len(mid) < len(ev.ends_full)))
    else:
        ev.ends_full = []
    return ev


def asks(ev: Events) -> dict[str, tuple[list[float], list[float]]]:
    """Per question: (times of true events, times of non-events)."""
    return {"bid": ([a for a, _ in ev.bids], [b for _, b in ev.bids]), "bid_short": ([a for a, _ in ev.bids_short], [b for _, b in ev.bids_short]),
            "sp-0.3": (ev.ends, ev.pauses), "sp+0.3": (ev.ends, ev.pauses), "endmid": (ev.ends_full, ev.midturn)}


# --- scoring --------------------------------------------------------------------------------------------------------

def score_track(face: np.ndarray, own: list[Segment], other: list[Segment] | None, judge: Judge, *, shift_s: float = 0.0,
                seed: int = 0) -> list[dict]:
    """Every question of one clip: [{task, y, t, p, scored}], y = 1 for a true event. ``shift_s`` moves every question
    in time (a control, or a correction for a video that trails its audio). ``scored`` is False when the window
    starts before the clip or has a face in under half of its frames."""
    n = len(face)
    reg = lambda segs: [(s.start, s.end) for s in segs or []]
    own_m = speaking_mask(reg(own), n); other_m = speaking_mask(reg(other), n) if other is not None else None
    track = features(face, own_m, other_m, judge)
    found = face[:, 0] > 0.5
    out = []
    for task, (pos, neg) in asks(events(own, other, n / HZ, seed)).items():
        net = judge.net_of(task)
        for y, times in ((1, pos), (0, neg)):
            if not len(times):
                continue
            p, ok = judge.probabilities(track, net, np.asarray(times, float) + shift_s)
            for t, pi, oki in zip(times, p, ok):
                last = min(judge.last_frame(net, t + shift_s + DECISION_LAG_S[net]), n - 1); lo = max(last - judge.ctx[net] + 1, 0)
                share = float(found[lo: last + 1].mean()) if last >= lo else 0.0
                out.append({"task": task, "y": y, "t": round(float(t), 3), "p": round(float(pi), 4), "scored": bool(oki and share >= MIN_FACE_SHARE)})
    return out


def auc_with_interval(clips: list[list[dict]], task: str, n_boot: int = 500, seed: int = 0) -> dict:
    """AUC of one task over the scored questions of every clip, with a 95 % interval from resampling clips."""
    per = [([q["p"] for q in c if q["task"] == task and q["scored"] and q["y"] == 1],
            [q["p"] for q in c if q["task"] == task and q["scored"] and q["y"] == 0]) for c in clips]
    per = [c for c in per if c[0] or c[1]]
    pos = [p for c in per for p in c[0]]; neg = [p for c in per for p in c[1]]
    res = {"n_pos": len(pos), "n_neg": len(neg), "auc": None, "lo": None, "hi": None,
           "p_pos_median": float(np.median(pos)) if pos else None, "p_neg_median": float(np.median(neg)) if neg else None}
    if len(pos) < 5 or len(neg) < 5:
        return res
    res["auc"] = float(cues.auc(pos, neg))
    rng = np.random.default_rng(seed); vals = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(per), len(per))
        bp = [p for i in pick for p in per[i][0]]; bn = [p for i in pick for p in per[i][1]]
        if bp and bn:
            vals.append(cues.auc(bp, bn))
    res["lo"], res["hi"] = (float(v) for v in np.percentile(vals, [2.5, 97.5]))
    return res


def summarise(clips: list[list[dict]], judge: Judge) -> dict:
    out = {}
    for task in TASKS:
        r = auc_with_interval(clips, task)
        ref = judge.meta.get("reference", {}).get(judge.net_of(task), {})
        r["question"] = QUESTION[task]; r["judge_auc_on_people"] = ref.get("auc")
        out[task] = r
    return out


def score_run(run_dir: str | Path, manifest: str | None = None, *, judge_path: str | Path, force: bool = False) -> dict:
    """`ovfdb score-cues`: track each clip's agent video, find both parties' speech, ask the judge its questions.

    Writes `<clip>/lanes/face.npy` (the tracker's output, kept), `<clip>/cues.json` (every question with the judge's
    probability) and `<run>/cues_summary.json`. Clips without an agent video are skipped and counted."""
    from ovfdb.score import pipeline, vad
    run_dir = Path(run_dir)
    judge = Judge.load(judge_path)
    rows, _ = pipeline.iter_rows(run_dir, pipeline._resolve_manifest(run_dir, manifest))
    seen, clips, skipped = set(), [], []
    for sample, clip_dir, run in rows:
        if clip_dir in seen:
            continue
        seen.add(clip_dir)
        video = clip_dir / "agent.mp4"
        if not video.exists():
            skipped.append({"clip": clip_dir.name, "reason": "no agent video"}); continue
        dst = clip_dir / "cues.json"
        if dst.exists() and not force:
            clips.append(json.loads(dst.read_text())["questions"]); continue
        try:
            if not (clip_dir / "lanes" / "face.npy").exists():
                L.extract(video, clip_dir / "lanes", sync=False)
            face, _ = L.load(clip_dir / "lanes")
            seg = lambda wav: [Segment(start=a, end=b) for a, b in vad.detect(Path(wav)).regions]
            own = seg(clip_dir / "agent.wav")
            other = seg(sample.user_audio_path) if sample.user_audio_path and Path(sample.user_audio_path).exists() else None
            qs = score_track(face, own, other, judge)
        except Exception as e:  # noqa: BLE001 - one unreadable clip must not stop the run
            log.warning("%s: %s: %s", clip_dir.name, type(e).__name__, e)
            skipped.append({"clip": clip_dir.name, "reason": f"{type(e).__name__}: {e}"}); continue
        found = float((face[:, 0] > 0.5).mean()) if len(face) else 0.0
        dst.write_text(json.dumps({"clip_id": sample.clip_id, "judge": judge.meta.get("name"), "events": "utterances joined at 0.64 s; bids matched on time since own speech", "frames": len(face),
                                   "face_found_share": round(found, 4), "questions": qs}, indent=1))
        clips.append(qs)
    summary = {"run": run_dir.name, "judge": judge.meta.get("name"), "licence": judge.meta.get("licence"),
               "clips": len(clips), "skipped": skipped, "tasks": summarise(clips, judge)}
    (run_dir / "cues_summary.json").write_text(json.dumps(summary, indent=1))
    return summary


def score_people(manifest: str | Path, out_dir: str | Path, *, judge_path: str | Path, force: bool = False) -> dict:
    """The human reference on the same clips: every person on video in a manifest (the user and, where the dataset
    has it, the partner), each video once, scored exactly as an agent is. Writes `<out_dir>/<clip>_<video name>/`
    with the track and `cues.json`, and `<out_dir>/cues_summary.json`."""
    from ovfdb.score import vad
    judge = Judge.load(judge_path)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in Path(manifest).read_text().splitlines() if line.strip()]
    seen, clips, skipped = set(), [], []
    for r in rows:
        for mine, other in (("partner", "user"), ("user", "partner")):
            v = r.get(f"{mine}_video_path")
            if not v or v in seen or not Path(v).exists():
                continue
            seen.add(v)
            d = out_dir / f"{r['clip_id']}_{Path(v).stem}"
            dst = d / "cues.json"
            if dst.exists() and not force:
                clips.append(json.loads(dst.read_text())["questions"]); continue
            try:
                if not (d / "lanes" / "face.npy").exists():
                    L.extract(Path(v), d / "lanes", sync=False)
                face, _ = L.load(d / "lanes")
                seg = lambda wav: [Segment(start=a, end=b) for a, b in vad.detect(Path(wav)).regions]
                oa = r.get(f"{other}_audio_path")
                qs = score_track(face, seg(r[f"{mine}_audio_path"]), seg(oa) if oa and Path(oa).exists() else None, judge)
            except Exception as e:  # noqa: BLE001
                log.warning("%s: %s: %s", d.name, type(e).__name__, e)
                skipped.append({"clip": d.name, "reason": f"{type(e).__name__}: {e}"}); continue
            dst.write_text(json.dumps({"clip_id": r["clip_id"], "video": v, "judge": judge.meta.get("name"), "events": "utterances joined at 0.64 s; bids matched on time since own speech", "frames": len(face),
                                       "face_found_share": round(float((face[:, 0] > 0.5).mean()), 4) if len(face) else 0.0, "questions": qs}, indent=1))
            clips.append(qs)
    summary = {"run": "people in " + Path(manifest).name, "judge": judge.meta.get("name"), "licence": judge.meta.get("licence"),
               "clips": len(clips), "skipped": skipped, "tasks": summarise(clips, judge)}
    (out_dir / "cues_summary.json").write_text(json.dumps(summary, indent=1))
    return summary


def table(summaries: list[dict]) -> str:
    """Markdown table of one or more run summaries (one row per run and question)."""
    f = lambda v: "–" if v is None else f"{v:.3f}"
    rows = ["| run | question | true events | non-events | AUC [95 % interval] | judge on people |", "|---|---|---|---|---|---|"]
    for s in summaries:
        for task in TASKS:
            r = s["tasks"][task]
            rows.append(f"| {s['run']} | {r['question']} | {r['n_pos']} | {r['n_neg']} | {f(r['auc'])} [{f(r['lo'])}, {f(r['hi'])}] | {f(r['judge_auc_on_people'])} |")
    return "\n".join(rows)
