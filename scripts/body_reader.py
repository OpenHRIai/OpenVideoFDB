"""Body reader: a robot's joint angles from video (`ovfdb/score/body_reader.py`), for the cue judge on a body without a face.

    scripts/fetch_g1_model.sh                                             # once: the robot's public model
    uv run --extra robot python scripts/body_reader.py calibrate PICTURE_OR_VIDEO --out my_camera.json [--at 1.0]
    uv run --extra robot python scripts/body_reader.py check POSES_FOLDER --camera my_camera.json
    uv run --extra robot python scripts/body_reader.py run RUN_FOLDER --camera my_camera.json
    uv run python scripts/body_face_track.py RUN_FOLDER --map g1_turn_bend
    uv run ovfdb score-cues RUN_FOLDER

`calibrate` finds the camera from one picture of the body at rest and writes it, with a picture of the fit next to
it. `check` reads pictures of known poses (`poses.json` in the folder: `file` and `actual` angles in degrees per
picture) and prints, per joint, the degrees read per degree drawn. `run` reads every clip of a run folder
(`<clip>/agent.mp4`) into `<clip>/lanes/body.npz`. `--camera` is a file written by `calibrate`, or the name of a
stored calibration: `g1_kinesics_replay`, `g1_kinesics_live`.
"""
import argparse
import json
from pathlib import Path

from ovfdb.score import body_reader as R


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--body", default="unitree_g1", choices=sorted(R.BODIES))
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrate"); c.add_argument("picture"); c.add_argument("--out", required=True)
    c.add_argument("--at", type=float, default=1.0, help="for a video: the time of the picture, in seconds")
    c.add_argument("--threshold", type=int, default=28, help="grey level above which a pixel belongs to the body")
    k = sub.add_parser("check"); k.add_argument("folder"); k.add_argument("--camera", required=True)
    k.add_argument("--scale", type=float, default=1.0); k.add_argument("--fast", action="store_true"); k.add_argument("--out", default="")
    r = sub.add_parser("run"); r.add_argument("run_dir"); r.add_argument("--camera", required=True)
    r.add_argument("--scale", type=float, default=0.5); r.add_argument("--workers", type=int, default=6)
    r.add_argument("--limit", type=int, default=0); r.add_argument("--force", action="store_true")
    a = ap.parse_args()
    body = R.BODIES[a.body]
    if a.cmd == "calibrate":
        cal, drawer, target = R.calibrate(body, R.picture(a.picture, a.at), a.threshold)
        out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cal, indent=1) + "\n")
        R.overlay(drawer, target, body.rest_deg(), out.with_suffix(".png"))
        print(json.dumps(cal, indent=1))
    elif a.cmd == "check":
        res = R.check_poses(body, a.folder, R.camera(a.camera), scale=a.scale, fast=a.fast)
        if a.out:
            Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    else:
        R.read_run(body, a.run_dir, R.camera(a.camera), scale=a.scale, workers=a.workers, limit=a.limit, force=a.force)


if __name__ == "__main__":
    main()
