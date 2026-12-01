"""Lag of flash behind click in the loopback control recordings (step 2 of `results/av_offset_source.md`).

    uv run python scripts/av_offset_flash.py                 # every runs/av_offset/loopback/<name>/r<nn>/
    uv run python scripts/av_offset_flash.py --synthetic     # conversion-only check of `_webm_to_mp4`

For every recording of a run (source = MediaRecorder on the sender's own tracks, no WebRTC; raw = MediaRecorder on
the received tracks, the production recording; each as the WebM the browser wrote and as the MP4 after
`_webm_to_mp4`), the script finds the first white frame of each flash and the first loud sample of each click on
the file's own timestamps and reports flash minus click in milliseconds (positive = the video is late). It also
compares the flashes of `agent.mp4` with the clicks of `agent.wav` (the AudioWorklet path on the clip clock),
which is the pairing the cue judge uses. Per-event values go to `runs/av_offset/loopback/flash_records.jsonl`.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
OUT = REPO / "runs/av_offset/loopback"
SR = 16000


def flashes(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """(flash onset times, all frame times) in seconds on the container clock."""
    import av
    ts, lum = [], []
    with av.open(str(path)) as c:
        vs = c.streams.video[0]
        for fr in c.decode(vs):
            if fr.pts is None:
                continue
            ts.append(float(fr.pts * vs.time_base))
            y = fr.to_ndarray(format="gray")
            h, w = y.shape
            lum.append(float(y[h // 4: h // 2, w // 4: 3 * w // 4].mean()))
    ts, lum = np.array(ts), np.array(lum)
    on = lum > 128
    idx = np.flatnonzero(on[1:] & ~on[:-1]) + 1
    return ts[idx], ts


def audio_by_pts(path: Path) -> np.ndarray:
    """Mono 16 kHz audio placed on the container clock by each decoded frame's timestamp (index 0 = container time 0)."""
    import av
    with av.open(str(path)) as c:
        s = c.streams.audio[0]
        res = av.AudioResampler(format="s16", layout="mono", rate=SR)
        out = np.zeros(0, np.float32)
        first = None
        chunks = []
        for fr in c.decode(s):
            if first is None:
                first = float(fr.pts * s.time_base)
            for o in res.resample(fr):
                chunks.append(o.to_ndarray().reshape(-1).astype(np.float32) / 32768.0)
        x = np.concatenate(chunks) if chunks else out
    k = int(round((first or 0.0) * SR))
    return np.concatenate([np.zeros(k, np.float32), x]) if k >= 0 else x[-k:]


def clicks(x: np.ndarray) -> np.ndarray:
    """Onset time of each tone burst: first sample above 0.1 after 0.3 s without one."""
    loud = np.flatnonzero(np.abs(x) > 0.1)
    if len(loud) == 0:
        return np.zeros(0)
    keep = np.concatenate([[True], np.diff(loud) > 0.3 * SR])
    return loud[keep] / SR


def pair(fl: np.ndarray, cl: np.ndarray, skip_s: float = 2.0) -> list[float]:
    """Flash minus nearest click, ms, for clicks after `skip_s` with a flash within 0.5 s."""
    out = []
    for c in cl:
        if c < skip_s or len(fl) == 0:
            continue
        d = fl - c
        j = int(np.argmin(np.abs(d)))
        if abs(d[j]) < 0.5:
            out.append(float(d[j] * 1000))
    return out


def measure_run(run: Path) -> dict:
    meta = json.loads((run / "run.json").read_text())["meta"]
    rec: dict = {"name": run.parent.name, "run": run.name,
                 **{k: meta.get(k) for k in ("vdelay", "vjitter", "adelay", "sync", "recorder_start_s", "first_video_s")}}
    for stem in ("agent_source", "agent", "agent_played"):
        for ext in ("webm", "mp4"):
            p = run / f"{stem}.{ext}"
            if not p.exists():
                continue
            fl, ts = flashes(p)
            cl = clicks(audio_by_pts(p))
            lags = pair(fl, cl)
            dt = np.diff(ts)
            rec[f"{stem}.{ext}"] = {"lags_ms": lags, "n": len(lags), "median_ms": float(np.median(lags)) if lags else None,
                                    "n_frames": int(len(ts)), "dt_ms_median": float(np.median(dt) * 1000), "dt_ms_max": float(dt.max() * 1000),
                                    "first_frame_s": float(ts[0])}
            if stem == "agent" and ext == "mp4":
                import soundfile as sf
                w, _ = sf.read(str(run / "agent.wav"), dtype="float32")
                lw = pair(fl + (meta.get("recorder_start_s") or 0.0), clicks(w))
                rec["agent.mp4_video_vs_agent.wav"] = {"lags_ms": lw, "n": len(lw), "median_ms": float(np.median(lw)) if lw else None}
                la = pair(cl + (meta.get("recorder_start_s") or 0.0), clicks(w))
                rec["agent.mp4_audio_vs_agent.wav"] = {"lags_ms": la, "n": len(la), "median_ms": float(np.median(la)) if la else None}
    # receive-side figures from getStats: mean jitter-buffer delay per kind, and video minus audio estimated playout timestamp
    pr = json.loads((run / "probe.json").read_text())
    last: dict = {}
    diffs = []
    by_t: dict = {}
    for s in pr.get("stats", []):
        if s["type"] != "inbound-rtp":
            continue
        last[s["kind"]] = s
        if "estimatedPlayoutTimestamp" in s:
            by_t.setdefault(s["t"], {})[s["kind"]] = s["estimatedPlayoutTimestamp"]
    for v in by_t.values():
        if len(v) == 2:
            diffs.append(v["video"] - v["audio"])
    if "audio" in last and "video" in last:
        a, v = last["audio"], last["video"]
        rec["stats"] = {"audio_jitter_buffer_ms": 1000 * a["jitterBufferDelay"] / max(1, a["jitterBufferEmittedCount"]),
                        "video_jitter_buffer_ms": 1000 * v["jitterBufferDelay"] / max(1, v["jitterBufferEmittedCount"]),
                        "video_min_delay_ms": 1000 * v.get("jitterBufferMinimumDelay", 0) / max(1, v["jitterBufferEmittedCount"]),
                        "audio_min_delay_ms": 1000 * a.get("jitterBufferMinimumDelay", 0) / max(1, a["jitterBufferEmittedCount"]),
                        "playout_ts_video_minus_audio_ms_median": float(np.median(diffs)) if diffs else None,
                        "frames_dropped": v.get("framesDropped"), "freezes": v.get("freezeCount")}
    return rec


def synthetic() -> None:
    """A WebM written by ffmpeg with a known alignment (white frame and tone burst at each whole second), through
    the production `_webm_to_mp4`: what the conversion alone does to timing. Also a variable-frame-rate variant."""
    from ovfdb.harness.providers.playwright_avatar import _webm_to_mp4
    d = OUT / "synthetic"; d.mkdir(parents=True, exist_ok=True)
    vf = "geq=lum='if(lt(mod(T,1),0.1),235,32)':cb=128:cr=128"
    af = "aevalsrc='if(lt(mod(t,1),0.03),0.8*sin(2*PI*1000*t),0)':s=48000:d=30"
    for name, extra in (("cfr30", []), ("vfr_drop", ["-vf", "select='not(between(mod(n,90),30,40))'", "-fps_mode", "vfr"])):
        webm = d / f"{name}.webm"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s=640x360:r=30:d=30,format=yuv420p,{vf}",
                        "-f", "lavfi", "-i", af, *extra, "-c:v", "libvpx", "-b:v", "1M", "-c:a", "libopus", str(webm)], check=True)
        _webm_to_mp4(webm, d / f"{name}.mp4")
        row = {"name": name}
        for ext in ("webm", "mp4"):
            fl, ts = flashes(d / f"{name}.{ext}")
            lags = pair(fl, clicks(audio_by_pts(d / f"{name}.{ext}")), skip_s=0.5)
            row[ext] = {"n": len(lags), "median_ms": float(np.median(lags)), "min_ms": float(min(lags)), "max_ms": float(max(lags)),
                        "n_frames": int(len(ts)), "dt_ms_max": float(np.diff(ts).max() * 1000)}
        print(json.dumps(row))
        (d / f"{name}.json").write_text(json.dumps(row, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    if a.synthetic:
        synthetic(); sys.exit()
    rows = []
    with open(OUT / "flash_records.jsonl", "w") as f:
        for run in sorted(OUT.glob("*/r[0-9][0-9]")):
            if not (run / "run.json").exists():
                continue
            r = measure_run(run)
            f.write(json.dumps(r) + "\n"); rows.append(r)
            g = lambda k: (f"{r[k]['median_ms']:+.0f}" if r.get(k) and r[k]["median_ms"] is not None else "na")  # noqa: E731
            st = r.get("stats", {})
            print(f"{r['name']:>16} {r['run']} src.webm {g('agent_source.webm')} src.mp4 {g('agent_source.mp4')} raw.webm {g('agent.webm')} raw.mp4 {g('agent.mp4')} played.webm {g('agent_played.webm')} played.mp4 {g('agent_played.mp4')} "
                  f"mp4video-wav {g('agent.mp4_video_vs_agent.wav')} mp4audio-wav {g('agent.mp4_audio_vs_agent.wav')} "
                  f"jbA {st.get('audio_jitter_buffer_ms', 0):.0f} jbV {st.get('video_jitter_buffer_ms', 0):.0f} minV {st.get('video_min_delay_ms', 0):.0f} "
                  f"ptsV-A {st.get('playout_ts_video_minus_audio_ms_median')}")
