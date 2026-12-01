"""Audio-video lag on the stored avatar recordings (no new runs). Step 1 of `results/av_offset_source.md`.

    uv run python scripts/av_offset_stored.py tracks  --jobs 8      # per-frame mouth track of every agent.mp4
    uv run python scripts/av_offset_stored.py measure               # lags -> runs/av_offset/stored/records.jsonl

`tracks` decodes every frame of `runs_nv/<run>/<row>/agent.mp4` (not the 10 Hz grid of `ovfdb/score/lanes.py`),
runs the same MediaPipe face landmarker and stores, per frame, its presentation time, `jawOpen` and the
geometric mouth opening: `runs/av_offset/stored/<run>/<row>.npz`.

`measure` computes, per clip:
  a. `wav_vs_mp4_ms`: how much later the same sound sits in the audio track of `agent.mp4` (MediaRecorder
     path) than in `agent.wav` (AudioWorklet path); waveform cross-correlation, +-2 s, whole clip and 10 s windows.
  b. `mouth_vs_mp4_ms`, `mouth_vs_wav_ms`: lag of the mouth-opening track behind each audio (positive = the video
     is late), peak of the cross-correlation of jawOpen with the audio level on a 100 Hz grid, +-1 s.
  c. the same lags in 10 s windows (hop 5 s) and the slope of a line through them (drift, ms per minute).
  d. frame timing of `agent.mp4`: frame count, frame intervals, gaps, and the page's start-up times.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
RUNS = {"heygen": "runs_nv/heygen_a2av", "anam": "runs_nv/anam_a2av", "tavus": "runs_nv/tavus_av2av"}
OUT = REPO / "runs/av_offset/stored"
SR = 16000
GRID = 100            # Hz, grid of the mouth / audio-level correlation
MAX_W = 640


# ---------------------------------------------------------------- tracks

def mouth_track(video: Path, out: Path) -> dict:
    """Every decoded frame: pts (s), found, jawOpen, mouth_open, source width before our pad (not recoverable -> stored size)."""
    import av
    import mediapipe as mp

    from ovfdb.score import lanes
    lmk = lanes._landmarker(lanes.ensure_model())
    jaw_ix = 1 + lanes._BS_IX["jawOpen"]
    mo_ix = lanes.FEATURES.index("mouth_open")
    pts, found, jaw, mo = [], [], [], []
    last_ms = -1
    with av.open(str(video)) as c:
        vs = c.streams.video[0]
        vs.thread_type = "AUTO"
        W, H = vs.codec_context.width, vs.codec_context.height
        sc = min(1.0, MAX_W / W)
        w, h = int(round(W * sc / 2) * 2), int(round(H * sc / 2) * 2)
        for fr in c.decode(vs):
            t = float(fr.pts * vs.time_base)
            ms = max(int(round(t * 1000)), last_ms + 1)
            last_ms = ms
            img = fr.reformat(width=w, height=h, format="rgb24").to_ndarray()
            res = lmk.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img)), ms)
            row = lanes.frame_features(res)
            pts.append(t); found.append(row[0]); jaw.append(row[jaw_ix]); mo.append(row[mo_ix])
    lmk.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, pts=np.array(pts, np.float64), found=np.array(found, np.float32), jaw=np.array(jaw, np.float32),
             mouth_open=np.array(mo, np.float32))
    return {"video": str(video), "n_frames": len(pts)}


def _track_job(args):
    video, out = args
    try:
        return mouth_track(Path(video), Path(out))
    except Exception as e:  # noqa: BLE001
        return {"video": video, "error": repr(e)}


def cmd_tracks(a) -> None:
    jobs = []
    for name, root in RUNS.items():
        for mp4 in sorted((REPO / root).glob("*/agent.mp4")):
            out = OUT / name / f"{mp4.parent.name}.npz"
            if not out.exists():
                jobs.append((str(mp4), str(out)))
    print(f"{len(jobs)} videos to track", flush=True)
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, r in enumerate(ex.map(_track_job, jobs)):
            if "error" in r or i % 25 == 0:
                print(i, r, flush=True)


# ---------------------------------------------------------------- lag estimators (pure)

def xcorr_lag(a: np.ndarray, b: np.ndarray, rate: float, max_lag_s: float) -> tuple[float, float]:
    """Lag of `b` behind `a` in seconds (positive = the same content is later in b) and the peak normalised
    correlation. Parabolic interpolation of the peak; (nan, 0) when either signal is flat."""
    n = min(len(a), len(b))
    a = np.asarray(a[:n], np.float64); b = np.asarray(b[:n], np.float64)
    a = a - a.mean(); b = b - b.mean()
    sa, sb = np.sqrt((a * a).sum()), np.sqrt((b * b).sum())
    if n < 8 or sa < 1e-9 or sb < 1e-9:
        return float("nan"), 0.0
    m = 1 << int(np.ceil(np.log2(2 * n)))
    c = np.fft.irfft(np.fft.rfft(b, m) * np.conj(np.fft.rfft(a, m)), m)      # c[k] = sum b[i+k] a[i]
    L = min(int(round(max_lag_s * rate)), n - 1)
    lags = np.arange(-L, L + 1)
    v = c[lags % m] / (sa * sb)
    i = int(np.argmax(v))
    d = 0.0
    if 0 < i < len(v) - 1:
        den = v[i - 1] - 2 * v[i] + v[i + 1]
        if abs(den) > 1e-12:
            d = 0.5 * (v[i - 1] - v[i + 1]) / den
    return float((lags[i] + d) / rate), float(v[i])


def level(x: np.ndarray, sr: int = SR, grid: int = GRID) -> np.ndarray:
    """Audio level (RMS) per 1/grid s block; block k covers [k/grid, (k+1)/grid) and is treated as the value at its centre."""
    n = sr // grid
    m = len(x) // n
    return np.sqrt((x[: m * n].reshape(m, n).astype(np.float64) ** 2).mean(1))


def on_grid(pts: np.ndarray, val: np.ndarray, n: int, grid: int = GRID) -> np.ndarray:
    """Linear interpolation of a per-frame track at the block centres (k + 0.5) / grid."""
    ok = np.isfinite(val)
    if ok.sum() < 2:
        return np.zeros(n)
    t = (np.arange(n) + 0.5) / grid
    return np.interp(t, pts[ok], val[ok])


def windows(n: int, rate: float, win_s: float = 10.0, hop_s: float = 5.0):
    w, h = int(win_s * rate), int(hop_s * rate)
    for s in range(0, max(1, n - w + 1), h):
        yield s, min(n, s + w)


# ---------------------------------------------------------------- measure

def read_audio(path: Path) -> np.ndarray:
    """Mono 16 kHz float32 through the ffmpeg command line, which applies the MP4 edit list (AAC priming)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0


def measure_clip(name: str, row: Path) -> dict:
    rec: dict = {"vendor": name, "row": row.name}
    run = json.loads((row / "run.json").read_text())
    meta = run.get("meta", {})
    for k in ("first_video_s", "first_audio_s", "recorder_start_s", "stop_s", "join_s", "max_drift_ms", "webm_bytes"):
        rec[k] = meta.get(k)
    rec["errors"] = run.get("errors")
    tr = np.load(OUT / name / f"{row.name}.npz")
    pts, jaw = tr["pts"], tr["jaw"]
    dt = np.diff(pts)
    rec.update(n_frames=int(len(pts)), first_pts_s=float(pts[0]), last_pts_s=float(pts[-1]),
               mean_fps=float((len(pts) - 1) / (pts[-1] - pts[0])),
               dt_ms_median=float(np.median(dt) * 1000), dt_ms_p95=float(np.percentile(dt, 95) * 1000),
               dt_ms_max=float(dt.max() * 1000), n_gaps_over_100ms=int((dt > 0.1).sum()),
               gap_total_s=float(dt[dt > 0.1].sum()), found_rate=float(tr["found"].mean()))
    wav = read_audio(row / "agent.wav")
    mp4 = read_audio(row / "agent.mp4")
    rec.update(wav_s=len(wav) / SR, mp4_audio_s=len(mp4) / SR)
    # a. the two audios against each other
    lag, pk = xcorr_lag(wav, mp4, SR, 2.0)
    rec.update(wav_vs_mp4_ms=lag * 1000, wav_vs_mp4_peak=pk)
    n = min(len(wav), len(mp4))
    aw = []
    for s, e in windows(n, SR):
        if np.sqrt((wav[s:e] ** 2).mean()) < 0.005:
            continue
        lg, p = xcorr_lag(wav[s:e], mp4[s:e], SR, 2.0)
        if p >= 0.3:
            aw.append({"t_s": (s + e) / 2 / SR, "lag_ms": lg * 1000, "peak": p})
    rec["wav_vs_mp4_windows"] = aw
    # b, c. mouth against each audio
    for key, x in (("mp4", mp4), ("wav", wav)):
        lv = level(x)
        m = on_grid(pts, jaw, len(lv))
        lag, pk = xcorr_lag(lv, m, GRID, 1.0)
        rec[f"mouth_vs_{key}_ms"] = lag * 1000
        rec[f"mouth_vs_{key}_peak"] = pk
        wins = []
        for s, e in windows(len(lv), GRID):
            if (lv[s:e] > 0.01).mean() < 0.2:          # at least 2 s of sound in the window
                continue
            lg, p = xcorr_lag(lv[s:e], m[s:e], GRID, 1.0)
            if p >= 0.3:
                wins.append({"t_s": (s + e) / 2 / GRID, "lag_ms": lg * 1000, "peak": p})
        rec[f"mouth_vs_{key}_windows"] = wins
        if len(wins) >= 3:
            t = np.array([w["t_s"] for w in wins]); v = np.array([w["lag_ms"] for w in wins])
            rec[f"mouth_vs_{key}_slope_ms_per_min"] = float(np.polyfit(t, v, 1)[0] * 60)
            rec[f"mouth_vs_{key}_within_sd_ms"] = float(v.std())
    rec["speech_s"] = float((level(wav) > 0.01).mean() * len(wav) / SR)
    return rec


def _measure_job(args):
    name, row = args
    try:
        return measure_clip(name, Path(row))
    except Exception as e:  # noqa: BLE001
        return {"vendor": name, "row": Path(row).name, "error": repr(e)}


def cmd_measure(a) -> None:
    jobs = [(name, str(mp4.parent)) for name, root in RUNS.items() for mp4 in sorted((REPO / root).glob("*/agent.mp4"))
            if (OUT / name / f"{mp4.parent.name}.npz").exists()]
    with ProcessPoolExecutor(a.jobs) as ex, open(OUT / "records.jsonl", "w") as f:
        for r in ex.map(_measure_job, jobs):
            f.write(json.dumps(r) + "\n")
            if "error" in r:
                print(r, flush=True)
    print("wrote", OUT / "records.jsonl", len(jobs), "clips")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["tracks", "measure"])
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    {"tracks": cmd_tracks, "measure": cmd_measure}[a.cmd](a)
