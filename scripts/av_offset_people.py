"""Baseline for scripts/av_offset_stored.py: the same per-frame mouth track and lag estimate on the people in the
NVIDIA test clips (original camera recordings, no WebRTC, no recorder of ours). Local only; nothing is uploaded.

    uv run python scripts/av_offset_people.py     # -> runs/av_offset/stored/people/*.npz, people_records.jsonl
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import av_offset_stored as S  # noqa: E402


def job(d: str) -> dict:
    d = Path(d)
    video = Path(json.loads((d / "lanes/face.json").read_text())["video"])
    out = S.OUT / "people" / f"{d.name}.npz"
    try:
        if not out.exists():
            S.mouth_track(video, out)
        tr = np.load(out)
        pts, jaw = tr["pts"], tr["jaw"]
        wav = S.read_audio(video.with_suffix(".wav"))
        lv = S.level(wav)
        m = S.on_grid(pts, jaw, len(lv))
        lag, pk = S.xcorr_lag(lv, m, S.GRID, 1.0)
        rec = {"vendor": "people", "row": d.name, "mouth_vs_wav_ms": lag * 1000, "mouth_vs_wav_peak": pk, "n_frames": int(len(pts)),
               "mean_fps": float((len(pts) - 1) / (pts[-1] - pts[0])), "found_rate": float(tr["found"].mean()),
               "speech_s": float((lv > 0.01).mean() * len(wav) / S.SR)}
        wins = []
        for s, e in S.windows(len(lv), S.GRID):
            if (lv[s:e] > 0.01).mean() < 0.2:
                continue
            lg, p = S.xcorr_lag(lv[s:e], m[s:e], S.GRID, 1.0)
            if p >= 0.3:
                wins.append({"t_s": (s + e) / 2 / S.GRID, "lag_ms": lg * 1000, "peak": p})
        rec["mouth_vs_wav_windows"] = wins
        if len(wins) >= 3:
            rec["mouth_vs_wav_within_sd_ms"] = float(np.std([w["lag_ms"] for w in wins]))
        return rec
    except Exception as e:  # noqa: BLE001
        return {"vendor": "people", "row": d.name, "error": repr(e)}


if __name__ == "__main__":
    dirs = [str(p) for p in sorted((REPO / "runs/cues_people/nvidia_test").glob("*_speaker*")) if (p / "lanes/face.json").exists()]
    with ProcessPoolExecutor(8) as ex, open(S.OUT / "people_records.jsonl", "w") as f:
        for r in ex.map(job, dirs):
            f.write(json.dumps(r) + "\n")
    R = [json.loads(l) for l in open(S.OUT / "people_records.jsonl")]
    ok = [r for r in R if "error" not in r and r["mouth_vs_wav_peak"] >= 0.3]
    v = np.array([r["mouth_vs_wav_ms"] for r in ok])
    print(len(R), "clips,", len(ok), "with peak >= 0.3; errors", sum("error" in r for r in R))
    print("mouth_vs_wav_ms median [quartiles]", np.percentile(v, [50, 25, 75]).round(0), "5/95", np.percentile(v, [5, 95]).round(0), "SD", v.std().round(0))
    w = [r["mouth_vs_wav_within_sd_ms"] for r in ok if "mouth_vs_wav_within_sd_ms" in r]
    print("within-clip SD of 10 s windows, median [quartiles]", np.percentile(w, [50, 25, 75]).round(0), "n", len(w))
