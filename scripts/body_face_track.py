"""A body reader's joint track -> the face track the cue judge reads, through a channel map.

For every clip of a run folder that holds `lanes/body.npz` (a body reader's output: joint angles in degrees from
rest at 10 frames per second, read from the clip's video), writes `lanes/face.npy` and `lanes/face.json` in the
format of `ovfdb.score.lanes`, filled as the channel map says (`ovfdb.score.body_map`). After it,

    uv run ovfdb score-cues <run folder> --judge data/models/cue_judge_candor_avatar4_v2.npz

runs unchanged: it finds the stored track and does not call the face tracker.

    uv run python scripts/body_face_track.py runs_nv/g1_turn_bend_moshi_bidcancel_tokens --map g1_turn_bend

A picture counts as 'body not found' when the reader's match there is worse than `--max-cost` (default 0.3).
"""
import argparse
import json
from pathlib import Path

import numpy as np

from ovfdb.score import body_map as B
from ovfdb.score import lanes as L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--map", default="g1_turn_bend", help="a channel map by name, or a path to one")
    ap.add_argument("--max-cost", type=float, default=0.3)
    a = ap.parse_args()
    m = B.get(a.map)
    n_clips, shares = 0, []
    for body in sorted(Path(a.run_dir).glob("*/lanes/body.npz")):
        d = np.load(body, allow_pickle=True)
        assert float(d["fps"]) == B.HZ, f"{body}: the reader's track must be at {B.HZ} frames per second"
        joints = {str(n): d["joints_deg"][:, j] for j, n in enumerate(d["joints"])}
        found = d["cost"] <= a.max_cost
        face = m.face_track(joints, found)
        np.save(body.parent / "face.npy", face)
        (body.parent / "face.json").write_text(json.dumps({
            "fps": B.HZ, "features": L.FEATURES, "n_rows": int(len(face)), "found_rate": float(found.mean()),
            "source": "body reader + channel map, not the face tracker", "body_track": body.name,
            "reader_cost_median": float(np.median(d["cost"])), "max_cost": a.max_cost, "channel_map": m.describe()}, indent=1))
        n_clips += 1; shares.append(float(found.mean()))
    print(f"{n_clips} clips; body found in {100 * np.mean(shares):.1f} % of pictures (lowest clip {100 * min(shares):.1f} %)" if shares else "no clips with lanes/body.npz")


if __name__ == "__main__":
    main()
