"""Channel map: the cue judge on a body without a face.

The cue judge (`ovfdb.score.cue_judge`) reads a face track: head direction, eye direction, mouth opening, blinks.
A robot may have none of these and still show its turn-taking intentions with what it has. A **channel map**
interprets the turn-taking signals through the body's affordances: it is a table, declared per body, that says
which movement the body is able to make shows which signal. Gaze on or off the partner becomes a torso turned
towards or away from the partner; an open mouth becomes a forward bend of the torso; a signal the body has no
affordance for is left at rest. In terms of the judge's inputs:

    body reader (pixels -> joint angles of the body, degrees)   ->   channel map   ->   face track   ->   cue judge

The reader is separate (a fit of the body's published 3D model to each video frame); this module starts from its
output. It builds rows in the layout of `ovfdb.score.lanes.FEATURES`, so `cue_judge.score_track` and every judge
file run unchanged, and a body is scored on the same questions, by the same networks, as people and avatars.

Each line of a map fills one tracker column, in one of three ways:

    native       the body has this channel itself; `gain` degrees per degree (a torso's direction as head direction)
    substituted  another movement stands for a channel the body lacks; the body's declared range of that movement is
                 laid onto the range people show on the replaced channel: column = rest + (value / full) x rise,
                 with `rest` and `rise` measured on people (HUMAN), never chosen per body
    rest         the body cannot show this channel; the column stays at people's resting value

Rules that keep a map from being tuned to the judge:
  1. A map is declared before scoring and stored with every score (`describe`).
  2. Every joint a map reads must have passed the reader's known-pose check on that body.
  3. The scale of a substituted channel is fixed by the rule above; a map chooses only `full`, the body's own range.
  4. Scores from a map are reported as such: which columns were native, substituted, or left at rest.

A column the map does not name is left at 0 and must not be among the judge's inputs (`check_judge`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ovfdb.score import lanes as L

HZ = 10

#: People's values on the tracker's columns: `rest` = median over people of the mean over their non-speaking frames,
#: `rise` = median over people of (mean over their speaking frames - mean over their non-speaking frames).
#: Measured 2026-11-30 on 300 people of 150 CANDOR conversations (every 11th packed file), frames with a face found.
HUMAN = {
    "jawOpen": {"rest": 0.0309, "rise": 0.0253},
    "mouth_open": {"rest": 0.0667, "rise": 0.0471},
    "eye_open": {"rest": 0.3129},
    "eyeBlinkLeft": {"rest": 0.3165},
    "eyeBlinkRight": {"rest": 0.2763},
}

KINDS = ("native", "substituted", "rest")


@dataclass(frozen=True)
class Line:
    column: str                 # a column of lanes.FEATURES
    kind: str                   # native | substituted | rest
    source: str = ""            # the body's joint (reader output), for native and substituted
    gain: float = 1.0           # native: column units per degree of the source
    full: float = 0.0           # substituted: degrees of the source that stand for people's whole rise on the column
    note: str = ""


@dataclass(frozen=True)
class ChannelMap:
    body: str
    about: str
    lines: tuple[Line, ...]

    @classmethod
    def from_dict(cls, d: dict) -> "ChannelMap":
        lines = tuple(Line(column=c, **v) for c, v in d["columns"].items())
        for ln in lines:
            if ln.column not in L.FEATURES:
                raise ValueError(f"channel map {d['body']}: '{ln.column}' is not a tracker column")
            if ln.kind not in KINDS:
                raise ValueError(f"channel map {d['body']}: column {ln.column} has kind '{ln.kind}', not one of {KINDS}")
            if ln.kind != "rest" and not ln.source:
                raise ValueError(f"channel map {d['body']}: column {ln.column} names no source")
            if ln.kind == "substituted" and (ln.full <= 0 or "rise" not in HUMAN.get(ln.column, {})):
                raise ValueError(f"channel map {d['body']}: column {ln.column} needs full > 0 and a measured human rise")
            if ln.kind == "rest" and ln.column not in HUMAN and ln.column not in ("iris_dx", "iris_dy", "head_pitch", "head_roll", "head_yaw"):
                raise ValueError(f"channel map {d['body']}: no resting value is known for column {ln.column}")
        return cls(body=d["body"], about=d.get("about", ""), lines=lines)

    @classmethod
    def load(cls, path: str | Path) -> "ChannelMap":
        return cls.from_dict(json.loads(Path(path).read_text()))

    def sources(self) -> list[str]:
        return sorted({ln.source for ln in self.lines if ln.source})

    def describe(self) -> dict:
        """What goes into a score's record: every column with how it was filled."""
        return {"body": self.body, "columns": {ln.column: {"kind": ln.kind, **({"source": ln.source} if ln.source else {}),
                                                           **({"gain": ln.gain} if ln.kind == "native" else {}),
                                                           **({"full_deg": ln.full, **HUMAN[ln.column]} if ln.kind == "substituted" else {})}
                                               for ln in self.lines}}

    def check_judge(self, judge_columns: list[str]) -> None:
        """Refuse a judge that reads a tracker column this map does not fill."""
        derived = {"d_head_yaw": "head_yaw", "d_head_pitch": "head_pitch", "d_head_roll": "head_roll", "head_motion": "head_yaw",
                   "head_angle": "head_yaw", "d_iris_dx": "iris_dx", "d_iris_dy": "iris_dy", "gaze_motion": "iris_dx",
                   **{c: "iris_dx" for c in ("gaze_rel_yaw", "gaze_rel_pitch", "eye_rel_yaw", "eye_rel_pitch", "gaze_angle", "d_gaze_yaw",
                                             "d_gaze_pitch", "gaze_motion_deg")}}
        have = {ln.column for ln in self.lines}
        missing = sorted({derived.get(c, c) for c in judge_columns} - have)
        if missing:
            raise ValueError(f"channel map {self.body} does not fill {missing}, which this judge reads")

    def face_track(self, joints_deg: dict[str, np.ndarray], found: np.ndarray | None = None) -> np.ndarray:
        """Reader output -> rows (T, len(lanes.FEATURES)) as the face tracker would give them.

        ``joints_deg``: for each source joint, its angle in degrees relative to the body's rest pose, one value per
        frame at 10 frames per second. ``found`` (T,): False where the reader did not find the body; those rows are
        marked as 'no face', which the judge treats as missing."""
        n = len(next(iter(joints_deg.values())))
        ix = {c: i for i, c in enumerate(L.FEATURES)}
        out = np.zeros((n, len(L.FEATURES)), np.float32)
        out[:, ix["found"]] = 1.0 if found is None else np.asarray(found, bool)[:n]
        for ln in self.lines:
            if ln.kind == "rest":
                out[:, ix[ln.column]] = HUMAN.get(ln.column, {}).get("rest", 0.0)
                continue
            if ln.source not in joints_deg:
                raise KeyError(f"channel map {self.body}: the reader gave no '{ln.source}'")
            v = np.asarray(joints_deg[ln.source], np.float64)[:n]
            if ln.kind == "native":
                out[:, ix[ln.column]] = ln.gain * v
            else:
                h = HUMAN[ln.column]
                out[:, ix[ln.column]] = h["rest"] + np.clip(v / ln.full, 0.0, None) * h["rise"]
        return out


#: Unitree G1: a head fixed to the torso, no eyes, no mouth. The waist turn is the body's direction; with no eyes,
#: that direction is also its line of sight (the eye stays centred in the head). The forward bend at the waist
#: stands for the mouth: 20 degrees of bend for people's usual opening while speaking, as in the client mapping
#: `turn_bend` of pipecat-kinesics. Blinks cannot be shown.
G1_TURN_BEND = {
    "body": "unitree_g1",
    "about": "waist turn = head direction and line of sight; forward bend at the waist = mouth opening; no blinks",
    "columns": {
        "head_yaw": {"kind": "native", "source": "waist_yaw_joint", "gain": 1.0, "note": "positive towards image right, as the tracker's yaw"},
        "head_pitch": {"kind": "rest", "note": "the bend is used for the mouth"},
        "head_roll": {"kind": "rest"},
        "iris_dx": {"kind": "rest", "note": "no eyes: the eye is centred in the head, so gaze = head direction"},
        "iris_dy": {"kind": "rest"},
        "jawOpen": {"kind": "substituted", "source": "waist_pitch_joint", "full": 20.0},
        "mouth_open": {"kind": "substituted", "source": "waist_pitch_joint", "full": 20.0},
        "eyeBlinkLeft": {"kind": "rest"},
        "eyeBlinkRight": {"kind": "rest"},
        "eye_open": {"kind": "rest"},
    },
}

MAPS = {"g1_turn_bend": G1_TURN_BEND}


def get(name_or_path: str) -> ChannelMap:
    return ChannelMap.from_dict(MAPS[name_or_path]) if name_or_path in MAPS else ChannelMap.load(name_or_path)
