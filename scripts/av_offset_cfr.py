"""What the `-r 30` of `_webm_to_mp4` does to frame times (free check, no new recordings).

    uv run python scripts/av_offset_cfr.py loopback        # the loopback WebMs: compare with their own MP4s
    uv run python scripts/av_offset_cfr.py tavus           # the 91 stored Tavus MP4s that kept the WebM frame times

ffmpeg's `-r 30` on an MP4 output re-times video to a constant 30 frames per second by counting frames: output
frame n sits at n/30 s, and a frame is duplicated or dropped only when the input has slipped by more than about
one frame. Each input frame is identified by a checksum of its downscaled picture (`-f framecrc`), once with the
input's own timestamps and once after `-r 30 -fps_mode cfr`; the shift of a frame is its output time minus its
input time. Positive = the conversion made the video later. Output: runs/av_offset/cfr/<set>.jsonl, one row per file.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "runs/av_offset/cfr"
VF = "scale=64:36"


def crcs(path: Path, cfr: bool) -> list[tuple[float, str]]:
    cmd = ["ffmpeg", "-v", "error", "-fflags", "+genpts", "-i", str(path), "-an", "-vf", VF]
    cmd += ["-r", "30", "-fps_mode", "cfr"] if cfr else ["-fps_mode", "passthrough"]
    cmd += ["-c:v", "rawvideo", "-pix_fmt", "gray", "-f", "framecrc", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    tb = 1.0
    rows = []
    for ln in out.splitlines():
        if ln.startswith("#tb 0:"):
            a, b = ln.split(":")[1].strip().split("/")
            tb = int(a) / int(b)
        elif ln and not ln.startswith("#"):
            f = [x.strip() for x in ln.split(",")]
            rows.append((int(f[2]) * tb, f[5]))
    return rows


def shifts(path: Path) -> dict:
    src = crcs(path, False)
    t0 = src[0][0]                                   # ffmpeg starts the output at the first input frame
    first = {}
    for t, c in src:
        first.setdefault(c, []).append(t - t0)
    uniq = {c: ts[0] for c, ts in first.items() if len(ts) == 1}          # pictures that occur once in the input
    out = crcs(path, True)
    seen = set()
    sh, at = [], []
    for t, c in out:
        if c in uniq and c not in seen:              # first appearance of that picture in the output
            seen.add(c)
            sh.append((t - uniq[c]) * 1000); at.append(uniq[c])
    sh = np.array(sh)
    return {"file": str(path), "n_in": len(src), "n_out": len(out), "n_matched": len(sh), "first_frame_s": t0,
            "shift_ms_median": float(np.median(sh)), "shift_ms_p5": float(np.percentile(sh, 5)), "shift_ms_p95": float(np.percentile(sh, 95)),
            "shift_ms_min": float(sh.min()), "shift_ms_max": float(sh.max()),
            "shift_by_10s_ms": [float(np.median(sh[(np.array(at) >= a) & (np.array(at) < a + 10)])) for a in range(0, int(max(at)) - 9, 10)]}


if __name__ == "__main__":
    which = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    if which == "loopback":
        files = sorted((REPO / "runs/av_offset/loopback").glob("*/r[0-9][0-9]/agent.webm"))
    else:
        recs = [json.loads(l) for l in open(REPO / "runs/av_offset/stored/records.jsonl")]
        files = []
        for r in recs:
            if r["vendor"] != which:
                continue
            p = np.load(REPO / f"runs/av_offset/stored/{which}/{r['row']}.npz")["pts"]
            if not np.allclose(np.diff(p), 1 / 30, atol=2e-4):                 # kept the WebM's own frame times
                files.append(REPO / {"tavus": "runs_nv/tavus_av2av", "anam": "runs_nv/anam_a2av"}[which] / r["row"] / "agent.mp4")
    with ThreadPoolExecutor(4) as ex, open(OUT / f"{which}.jsonl", "w") as f:
        rows = []
        for r in ex.map(shifts, files):
            f.write(json.dumps(r) + "\n"); rows.append(r)
    med = np.array([r["shift_ms_median"] for r in rows])
    rng = np.array([r["shift_ms_p95"] - r["shift_ms_p5"] for r in rows])
    print(which, len(rows), "files; per-file median shift, ms: median [quartiles]", np.percentile(med, [50, 25, 75]).round(0), "min/max", med.min().round(0), med.max().round(0))
    print("  within-file 5th-to-95th percentile range of the shift, ms: median", np.median(rng).round(0), "max", rng.max().round(0))
    if which == "loopback":
        for r in rows:
            print("  ", "/".join(r["file"].split("/")[-3:-1]), r["n_in"], r["n_out"], round(r["shift_ms_median"]), r["shift_by_10s_ms"])
