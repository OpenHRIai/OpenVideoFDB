"""The bid and turn-end questions of the VRM runs under a second judge, on the tracks already extracted.

`ovfdb score-cues` writes `<clip>/cues.json` with the default judge (trained on CANDOR).  This script scores the same
tracker output (`<clip>/lanes`) with another judge file, by default the one trained on Seamless Interaction, and
writes `<clip>/cues_<tag>.json` and `runs/vrm_moshi_cues/report_<tag>.json`.

    uv run python scripts/vrm_cues_second_judge.py runs_nv/vrm_avatar_moshi_bidcancel_max04_tokens ...
"""

import argparse
import json
from pathlib import Path

from ovfdb.score import cue_judge as J, lanes as L, vad
from ovfdb.score.cues import Segment

ap = argparse.ArgumentParser()
ap.add_argument("runs", nargs="+")
ap.add_argument("--judge", default="data/models/cue_judge_seamless_avatar4_v2.npz")
ap.add_argument("--tag", default="seamless_v2")
ap.add_argument("--manifest", default="manifest/nvidia_test.jsonl")
ap.add_argument("--force", action="store_true")
a = ap.parse_args()

judge = J.Judge.load(a.judge)
rows = {r["clip_id"]: r for r in map(json.loads, Path(a.manifest).read_text().splitlines()) if r["bucket"] == "generation"}
cache: dict = {}


def segments(path: str) -> list:
    if path not in cache:
        cache[path] = [Segment(start=s, end=e) for s, e in vad.detect(Path(path)).regions]
    return cache[path]


out_file = Path(f"runs/vrm_moshi_cues/report_{a.tag}.json")
out = json.loads(out_file.read_text()) if out_file.exists() else {}
for run in a.runs:
    clips = []
    for d in sorted(Path(run).glob("*/lanes")):
        c = d.parent; cid = c.name.split("__")[0]; dst = c / f"cues_{a.tag}.json"
        if dst.exists() and not a.force:
            clips.append(json.loads(dst.read_text())["questions"]); continue
        face, _ = L.load(d)
        qs = J.score_track(face, segments(str(c / "agent.wav")), segments(rows[cid]["user_audio_path"]), judge)
        dst.write_text(json.dumps({"clip_id": cid, "judge": judge.meta.get("name"), "questions": qs}))
        clips.append(qs)
    out[Path(run).name] = {t: J.auc_with_interval(clips, t, n_boot=2000) for t in J.TASKS}
    print(Path(run).name, {t: ("too few" if v.get("auc") is None else f"{v['auc']:.2f} [{v['lo']:.2f}, {v['hi']:.2f}]") for t, v in out[Path(run).name].items()}, flush=True)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
