"""Per-vendor summary of runs/av_offset/stored/records.jsonl (see scripts/av_offset_stored.py). Prints medians [quartiles]."""
import json
import sys
from pathlib import Path

import numpy as np

R = [json.loads(l) for l in open(Path(__file__).resolve().parents[1] / "runs/av_offset/stored/records.jsonl")]


def q(v):
    v = np.array([x for x in v if x is not None and np.isfinite(x)])
    return f"{np.median(v):+.0f} [{np.percentile(v, 25):+.0f}, {np.percentile(v, 75):+.0f}] n={len(v)}" if len(v) else "na"


for ven in ("heygen", "anam", "tavus"):
    r = [x for x in R if x["vendor"] == ven and "error" not in x]
    ok = [x for x in r if x["mouth_vs_mp4_peak"] >= 0.3]
    print(f"== {ven}: {len(r)} clips, {len(ok)} with peak correlation >= 0.3")
    print("  wav_vs_mp4_ms (same sound later in mp4 audio):", q([x["wav_vs_mp4_ms"] for x in r if x["wav_vs_mp4_peak"] > 0.3]),
          " min/max", f"{min(x['wav_vs_mp4_ms'] for x in r if x['wav_vs_mp4_peak'] > 0.3):+.0f}/{max(x['wav_vs_mp4_ms'] for x in r if x['wav_vs_mp4_peak'] > 0.3):+.0f}")
    aw = [np.ptp([w["lag_ms"] for w in x["wav_vs_mp4_windows"]]) for x in r if len(x["wav_vs_mp4_windows"]) >= 2]
    print("  wav_vs_mp4 range across 10 s windows within a clip, ms:", q(aw), " max", f"{max(aw):.0f}" if aw else "")
    print("  mouth_vs_mp4_ms:", q([x["mouth_vs_mp4_ms"] for x in ok]), "| mouth_vs_wav_ms:", q([x["mouth_vs_wav_ms"] for x in r if x["mouth_vs_wav_peak"] >= 0.3]))
    print("  mouth_vs_mp4 5th/95th pct:", np.percentile([x["mouth_vs_mp4_ms"] for x in ok], [5, 95]).round(0))
    print("  within-clip SD of 10 s windows, ms:", q([x.get("mouth_vs_mp4_within_sd_ms") for x in ok]),
          "| slope ms/min:", q([x.get("mouth_vs_mp4_slope_ms_per_min") for x in ok]))
    cm = np.array([x["mouth_vs_mp4_ms"] for x in ok])
    print(f"  between-clip SD {cm.std():.0f} ms; IQR {np.percentile(cm, 75) - np.percentile(cm, 25):.0f} ms")
    print("  fps:", q([x["mean_fps"] for x in r]), "| dt median ms:", q([x["dt_ms_median"] for x in r]), "| dt max ms:", q([x["dt_ms_max"] for x in r]),
          "| gaps>100ms per clip:", q([x["n_gaps_over_100ms"] for x in r]), "| first_pts_s:", q([1000 * x["first_pts_s"] for x in r]))
    print("  first_video_s:", q([1000 * x["first_video_s"] for x in r if x["first_video_s"] is not None]), "ms | recorder_start ms:",
          q([1000 * x["recorder_start_s"] for x in r if x["recorder_start_s"] is not None]), "| mp4 audio minus video duration ms:",
          q([1000 * (x["mp4_audio_s"] - x["last_pts_s"]) for x in r]))
    for k in ("n_gaps_over_100ms", "gap_total_s", "dt_ms_max", "mean_fps", "first_audio_s", "speech_s", "join_s", "wav_vs_mp4_ms", "max_drift_ms"):
        xs = [(x[k], x["mouth_vs_mp4_ms"]) for x in ok if x.get(k) is not None]
        a, b = np.array(xs).T
        from scipy.stats import spearmanr
        print(f"    spearman(mouth_vs_mp4, {k}) = {spearmanr(a, b)[0]:+.2f}", end=";")
    print()
