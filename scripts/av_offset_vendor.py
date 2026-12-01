"""Analyse fresh vendor sessions recorded with scripts/av_offset_probe.py (step 3 of `results/av_offset_source.md`).

    uv run python scripts/av_offset_vendor.py            # every runs/av_offset/vendor/<vendor>/<row>/

Per session (-> runs/av_offset/vendor/records.jsonl):
  receive side, from the page's probe records (`probe.json`):
    video_delay_ms     presentation time minus estimated sender capture time of each presented frame
                       (requestVideoFrameCallback `presentationTime` - `captureTime`), median and 5th/95th percentile
    receive_delay_ms   arrival minus capture (`receiveTime` - `captureTime`): network and sender pacing
    jitter buffers     mean delay of the audio and of the video jitter buffer (getStats inbound-rtp)
    playout_skew_ms    video minus audio `estimatedPlayoutTimestamp`: positive = the video shown is newer than
                       the audio played, by the sender's own clock
    same_sync_group    whether the remote audio and video tracks carry the same stream id in the SDP
  recordings (mouth track = jawOpen of every frame, as in scripts/av_offset_stored.py):
    raw_lag_ms         mouth behind audio in agent.webm  (production recorder: MediaRecorder on the raw tracks)
    mp4_lag_ms         the same after `_webm_to_mp4` (agent.mp4), and against agent.wav
    played_lag_ms      mouth behind audio in agent_played.webm (each frame stamped when the element presents it)
    played_minus_raw_ms  shift between the two mouth tracks (cross-correlation), i.e. how much later the same
                       picture is in the played-out recording than in the production recording
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import av_offset_stored as S  # noqa: E402
import av_offset_flash as F  # noqa: E402

OUT = REPO / "runs/av_offset/vendor"
G = S.GRID


def pct(v, ps=(50, 5, 95)):
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    return [float(x) for x in np.percentile(v, ps)] if len(v) else None


def probe_summary(run: Path) -> dict:
    p = json.loads((run / "probe.json").read_text())
    st = p.get("stats", [])
    ref = next(s for s in st if "t_perf_ms" in s)
    t0 = ref["t_perf_ms"] - ref["t"] * 1000
    Fm = np.array([[np.nan if x is None else x for x in f] for f in p["frames"]], float)
    out: dict = {"n_presented": int(len(Fm))}
    if len(Fm):
        pres, recv, cap = Fm[:, 1] * 1000, Fm[:, 3] * 1000, Fm[:, 5] - t0
        out["video_delay_ms"] = pct(pres - cap); out["receive_delay_ms"] = pct(recv - cap); out["present_minus_receive_ms"] = pct(pres - recv)
        t = Fm[:, 1]
        out["video_delay_by_10s_ms"] = [float(np.nanmedian((pres - cap)[(t >= a) & (t < a + 10)])) for a in range(0, int(np.nanmax(t)) - 9, 10)]
        out["has_capture_time"] = bool(np.isfinite(cap).mean() > 0.5)
        # Without sender capture times: presentation time against the frame's own RTP media time. Its level is
        # arbitrary; its change within the session is the change of the video's delay.
        rtp = np.unwrap(Fm[:, 4] * (2 * np.pi / 2**32)) * (2**32 / (2 * np.pi)) / 90.0          # ms
        rel = pres - rtp
        rel = rel - np.nanpercentile(rel, 5)
        out["video_delay_change_ms"] = pct(rel, (50, 95, 99))
        out["video_delay_change_by_10s_ms"] = [float(np.nanmedian(rel[(t >= a) & (t < a + 10)])) for a in range(0, int(np.nanmax(t)) - 9, 10)]
        w = Fm[:, 7]
        ch = np.flatnonzero(np.diff(w) != 0)
        out["resolution_changes"] = [{"t_s": float(t[i + 1]), "width": int(w[i + 1]), "height": int(Fm[i + 1, 8])} for i in ch]
        out["first_resolution"] = [int(w[0]), int(Fm[0, 8])]
    for kind in ("audio", "video"):
        z = [s for s in st if s["type"] == "inbound-rtp" and s.get("kind") == kind and "jitterBufferDelay" in s]
        if len(z) >= 2:
            d = np.diff([s["jitterBufferDelay"] for s in z]); n = np.diff([s["jitterBufferEmittedCount"] for s in z])
            jb = 1000 * d[n > 0] / n[n > 0]
            out[f"{kind}_jitter_buffer_ms"] = pct(jb)
            last = z[-1]
            out[f"{kind}_last"] = {k: last.get(k) for k in ("packetsLost", "framesDropped", "freezeCount", "totalFreezesDuration", "concealedSamples",
                                                             "insertedSamplesForDeceleration", "removedSamplesForAcceleration", "framesPerSecond", "frameWidth", "decoderImplementation")}
    ar = [r for r in p.get("receivers", []) if r["kind"] == "audio" and r.get("rtp") is not None]
    if len(ar) > 10:
        # the audio receiver's last played packet: local play time against its RTP media time (48 kHz clock)
        tr = sorted({r["track"] for r in ar}, key=lambda k: -sum(1 for r in ar if r["track"] == k))[0]
        ar = [r for r in ar if r["track"] == tr]
        ts = np.array([r["src_ts_s"] for r in ar]) * 1000
        rtp = np.unwrap(np.array([r["rtp"] for r in ar], float) * (2 * np.pi / 2**32)) * (2**32 / (2 * np.pi)) / 48.0
        ts = ts - ts[0] if abs(ts[0]) > 1e7 else ts              # some builds report this on the wall clock
        rel = ts - rtp
        keep = np.concatenate([[True], np.diff(rtp) > 0])        # only samples where a new packet was played
        rel = rel[keep] - np.percentile(rel[keep], 5)
        out["audio_delay_change_ms"] = pct(rel, (50, 95, 99))
    by_t: dict = {}
    for s in st:
        if s["type"] == "inbound-rtp" and "estimatedPlayoutTimestamp" in s:
            by_t.setdefault(s["t"], {})[s["kind"]] = s["estimatedPlayoutTimestamp"]
    sk = [v["video"] - v["audio"] for v in by_t.values() if len(v) == 2]
    out["playout_skew_ms"] = pct(sk)
    rtt = [s["currentRoundTripTime"] * 1000 for s in st if s["type"] == "candidate-pair" and s.get("currentRoundTripTime") is not None]
    out["round_trip_ms"] = pct(rtt)
    mp = [s for s in st if s["type"] == "media-playout"]
    if len(mp) >= 2 and mp[-1]["totalSamplesCount"] > mp[0]["totalSamplesCount"]:
        out["playout_device_delay_ms"] = 1000 * (mp[-1]["totalPlayoutDelay"] - mp[0]["totalPlayoutDelay"]) / (mp[-1]["totalSamplesCount"] - mp[0]["totalSamplesCount"])
    msid = {}
    for d in p.get("sdp", []):
        kind = None
        for ln in d["lines"]:
            if ln.startswith("m="):
                kind = ln[2:].split()[0]
            elif ln.startswith("a=msid:") and kind:
                msid.setdefault(kind, set()).add(ln[7:].split()[0])
    out["stream_ids"] = {k: sorted(v) for k, v in msid.items()}
    out["same_sync_group"] = bool(msid.get("audio") and msid.get("video") and (msid["audio"] & msid["video"] - {"-"}))
    return out


def lag_of(video: Path, audio: np.ndarray, cache: Path, t_shift: float = 0.0) -> tuple[dict, np.ndarray, np.ndarray]:
    """Whole-file and per-utterance lag of jawOpen in `video` behind `audio` (already on that file's clock)."""
    from av_offset_utterances import utterances
    if not cache.exists():
        S.mouth_track(video, cache)
    tr = np.load(cache)
    lv = S.level(audio)
    m = S.on_grid(tr["pts"] + t_shift, tr["jaw"], len(lv))
    lag, pk = S.xcorr_lag(lv, m, G, 1.0)
    utt = []
    for s, e in utterances(lv):
        a, b = max(0, s - G), min(len(lv), e + G)
        lg, p = S.xcorr_lag(lv[a:b], m[a:b], G, 1.0)
        utt.append({"start_s": s / G, "end_s": e / G, "lag_ms": lg * 1000, "peak": p})
    return {"lag_ms": lag * 1000, "peak": pk, "utterances": utt, "n_frames": int(len(tr["pts"]))}, m, lv


def measure(run: Path) -> dict:
    import soundfile as sf
    rec: dict = {"vendor": run.parent.name, "row": run.name}
    meta = json.loads((run / "run.json").read_text())
    rec["errors"] = meta.get("errors"); rec["recorder_start_s"] = meta["meta"].get("recorder_start_s")
    rec.update(probe_summary(run))
    tracks = {}
    for stem in ("agent.webm", "agent.mp4", "agent_played.webm"):
        p = run / stem
        if not p.exists():
            continue
        r, m, lv = lag_of(p, F.audio_by_pts(p), run / f"mouth_{stem.replace('.', '_')}.npz")
        rec[{"agent.webm": "raw", "agent.mp4": "mp4", "agent_played.webm": "played"}[stem]] = r
        tracks[stem] = (m, lv)
    wav, _ = sf.read(str(run / "agent.wav"), dtype="float32")
    r, _, _ = lag_of(run / "agent.mp4", wav, run / "mouth_agent_mp4.npz", t_shift=rec["recorder_start_s"] or 0.0)
    rec["mp4_video_vs_wav"] = r
    if "agent.webm" in tracks and "agent_played.webm" in tracks:
        (m1, l1), (m2, l2) = tracks["agent.webm"], tracks["agent_played.webm"]
        a_lag, a_pk = S.xcorr_lag(l1, l2, G, 1.0)                     # audio clocks of the two files against each other
        v_lag, v_pk = S.xcorr_lag(m1, m2, G, 1.5)
        rec["played_minus_raw_ms"] = (v_lag - a_lag) * 1000
        rec["played_minus_raw_peak"] = v_pk
        n = min(len(m1), len(m2))
        rec["played_minus_raw_by_10s_ms"] = [float((S.xcorr_lag(m1[s:e], m2[s:e], G, 1.5)[0] - a_lag) * 1000) for s, e in S.windows(n, G, 10, 10)
                                             if m1[s:e].std() > 1e-3]
    return rec


if __name__ == "__main__":
    rows = []
    with open(OUT / "records.jsonl", "w") as f:
        for run in sorted(OUT.glob("*/*")):
            if not (run / "run.json").exists():
                continue
            r = measure(run)
            f.write(json.dumps(r) + "\n"); rows.append(r)
            g = lambda k: f"{r[k]['lag_ms']:+.0f}" if k in r else "na"  # noqa: E731
            print(f"{r['vendor']:>7} {r['row'][:8]} raw {g('raw')} mp4 {g('mp4')} mp4-vs-wav {g('mp4_video_vs_wav')} played {g('played')} played-raw {r.get('played_minus_raw_ms', float('nan')):+.0f} | "
                  f"capture time {r.get('has_capture_time')} video delay {r.get('video_delay_ms')} present-recv {r.get('present_minus_receive_ms')} v change {r.get('video_delay_change_ms')} a change {r.get('audio_delay_change_ms')} res {r.get('first_resolution')} {r.get('resolution_changes')} jbA {r.get('audio_jitter_buffer_ms')} jbV {r.get('video_jitter_buffer_ms')} "
                  f"skew {r.get('playout_skew_ms')} rtt {r.get('round_trip_ms')} same group {r.get('same_sync_group')} {r.get('stream_ids')} errors {r['errors']}")
