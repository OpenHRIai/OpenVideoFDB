"""WS11 phase 0: pilot on the stored fugubook avatar-to-avatar sessions (`plans/WS11-interactive-collection.md` §5).

Input: ``data/fugubook/raw/<session>/track_{a,b}.{mp4,webm}`` (+ ``lanes_{a,b}.json`` for the agent names), as
fetched by ``scripts/fugubook_fetch.py``.  Two stages, both resumable:

    uv run python scripts/fugubook_pilot.py prep --workers 4     # per side: 16 kHz audio, words, 25 Hz face track
    uv run python scripts/fugubook_pilot.py analyse              # offsets, events, mouth lead -> data/fugubook/pilot/

``prep`` writes ``data/fugubook/proc/<session>/<side>/``: ``audio16.wav``, ``audio16.words.json`` (faster-whisper),
``face.npy`` / ``face.json`` / ``frames.npz`` (``ovfdb.score.lanes`` at 25 Hz with frame times).
``analyse`` writes ``data/fugubook/pilot/sides.json`` (one record per side) and prints the report tables.

Audio-video offset: the mouth opening (inner-lip gap, at the frames' own presentation times) and the loudness of
the side's own audio are put on a 100 Hz grid and cross-correlated over the side's speech; the offset is the
lag of the peak, **positive when the mouth trails the sound**.  Estimated on the whole session, on each half of
it (their difference is the agreement check and the drift) and with the jaw blendshape as a second mouth measure.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

RAW = Path("data/fugubook/raw")
PROC = Path("data/fugubook/proc")
OUT = Path("data/fugubook/pilot")
GRID_HZ = 100                 # common grid for the offset estimate and the mouth curves
MAX_LAG_S = 1.5               # offset search range
UTTERANCE_MIN_S = 2.0         # utterances this long get their own offset estimate
N_BOOT = 1000                 # bootstrap resamples (whole sides)
MIN_SPEECH_S = 5.0            # a (half-)session needs this much own speech (with padding) for an offset estimate
VENDORS = ("tavus", "heygen", "anam", "avaturn")


# --- small pure helpers (unit-tested in tests/test_fugubook.py) -------------------------------------------------

def vendor_of(agent_id: str | None) -> str:
    """Vendor named in a fugubook agent id ('HeyGen Pedro 3' -> 'heygen'); 'unnamed' when none is."""
    n = (agent_id or "").lower()
    return next((v for v in VENDORS if v in n), "unnamed")


def to_grid(t: np.ndarray, v: np.ndarray, n: int, hz: int = GRID_HZ, max_gap_s: float = 0.25) -> np.ndarray:
    """Linear interpolation of samples (t, v) onto k / hz, k < n; NaN outside the samples and inside gaps > max_gap_s."""
    ok = np.isfinite(t) & np.isfinite(v)
    t, v = t[ok], v[ok]
    g = np.arange(n) / hz
    out = np.full(n, np.nan)
    if len(t) < 2:
        return out
    out = np.interp(g, t, v, left=np.nan, right=np.nan)
    i = np.clip(np.searchsorted(t, g, side="left"), 1, len(t) - 1)      # the sample at or after each grid point
    out[(t[i] - t[i - 1]) > max_gap_s] = np.nan
    return out


def envelope(x: np.ndarray, sr: int = 16000, hz: int = GRID_HZ) -> np.ndarray:
    """RMS loudness per 1 / hz block."""
    n = sr // hz
    m = len(x) // n
    return np.sqrt((x[: m * n].astype(np.float64).reshape(m, n) ** 2).mean(1))


def speech_mask(regions: list[tuple[float, float]], n: int, hz: int = GRID_HZ, pad_s: float = 0.5) -> np.ndarray:
    m = np.zeros(n, bool)
    for s, e in regions:
        m[max(0, int((s - pad_s) * hz)): min(n, int((e + pad_s) * hz) + 1)] = True
    return m


def corr_curve(mouth: np.ndarray, env: np.ndarray, mask: np.ndarray, hz: int = GRID_HZ,
               max_lag_s: float = MAX_LAG_S, min_speech_s: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(lags in s, correlation at each lag) of the mouth track against the log loudness over the frames in ``mask``.

    Lag k pairs the mouth at t + k with the sound at t, so a peak at a positive lag means the mouth trails the sound.
    NaN where fewer than ``min_speech_s`` (default MIN_SPEECH_S) seconds of data remain or a track is flat.
    """
    need = (MIN_SPEECH_S if min_speech_s is None else min_speech_s) * hz
    n = min(len(mouth), len(env), len(mask))
    m, a, w = mouth[:n].astype(np.float64), np.log1p(200.0 * env[:n] / (env[:n].max() + 1e-12)), mask[:n]
    L = int(max_lag_s * hz)
    lags = np.arange(-L, L + 1)
    corr = np.full(len(lags), np.nan)
    for j, k in enumerate(lags):
        mm = m[max(k, 0): n + min(k, 0)]
        aa = a[max(-k, 0): n + min(-k, 0)]
        ww = w[max(-k, 0): n + min(-k, 0)] & np.isfinite(mm)
        if ww.sum() < need:
            continue
        x, y = mm[ww], aa[ww]
        if x.std() < 1e-9 or y.std() < 1e-9:
            continue
        corr[j] = float(np.corrcoef(x, y)[0, 1])
    return lags / hz, corr


def peak_of(lags: np.ndarray, corr: np.ndarray) -> tuple[float, float] | None:
    """(lag in s, correlation) at the maximum, the lag refined by a parabola through its neighbours."""
    if not np.isfinite(corr).any():
        return None
    j = int(np.nanargmax(corr))
    d = 0.0
    if 0 < j < len(lags) - 1 and np.isfinite(corr[j - 1]) and np.isfinite(corr[j + 1]):
        den = corr[j - 1] - 2 * corr[j] + corr[j + 1]
        d = 0.5 * (corr[j - 1] - corr[j + 1]) / den if den < 0 else 0.0
    return float(lags[j] + d * (lags[1] - lags[0])), float(corr[j])


def offset_s(mouth: np.ndarray, env: np.ndarray, mask: np.ndarray, hz: int = GRID_HZ,
             max_lag_s: float = MAX_LAG_S, min_speech_s: float | None = None) -> tuple[float, float] | None:
    """(offset in s, correlation at the peak) of the mouth track against the loudness, over the frames in ``mask``.

    Positive offset = the mouth trails the sound.  None when there is too little data or no variation.
    """
    return peak_of(*corr_curve(mouth, env, mask, hz, max_lag_s, min_speech_s))


def half_time(curve: np.ndarray, t: np.ndarray) -> float | None:
    """The blog's t_1/2: the last time before 0 at which a mean opening curve is at or below half its value at 0."""
    i0 = int(np.argmin(np.abs(t)))
    m0 = curve[i0]
    if not np.isfinite(m0) or m0 <= 0:
        return None
    below = np.flatnonzero((t < 0) & (curve <= 0.5 * m0))
    return float(t[below[-1]]) if len(below) else None


# --- prep -------------------------------------------------------------------------------------------------------

def side_video(session_dir: Path, side: str, prefer: str = "mp4") -> Path | None:
    order = (".mp4", ".webm") if prefer == "mp4" else (".webm", ".mp4")
    return next((session_dir / f"track_{side}{e}" for e in order if (session_dir / f"track_{side}{e}").exists()), None)


def prep_side(args: tuple[str, str, str, str]) -> str:
    session, side, prefer, tag = args
    from ovfdb.score import asr, lanes
    video = side_video(RAW / session, side, prefer)
    if video is None:
        return f"{session}/{side}: no video"
    d = PROC / session / (side + tag)
    d.mkdir(parents=True, exist_ok=True)
    wav = d / "audio16.wav"
    try:
        if not wav.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", str(wav)], check=True)
        asr.load_or_transcribe(wav)
        if not (d / "face.json").exists():
            lanes.extract(video, d, fps=25, sync=False, extras=True)
    except Exception as e:  # noqa: BLE001 — one broken file must not stop the batch
        return f"{session}/{side}: FAILED {type(e).__name__}: {e}"
    return f"{session}/{side}: ok ({video.suffix})"


def cmd_prep(a) -> None:
    sessions = a.sessions or sorted(p.name for p in RAW.iterdir() if p.is_dir() and side_video(p, "a") and side_video(p, "b"))
    tag = "_webm" if a.prefer == "webm" else ""
    jobs = [(s, side, a.prefer, tag) for s in sessions for side in "ab"]
    print(f"{len(sessions)} sessions, {len(jobs)} sides")
    with ProcessPoolExecutor(a.workers) as ex:
        for i, msg in enumerate(ex.map(prep_side, jobs)):
            if "ok" not in msg or (i + 1) % 20 == 0:
                print(f"[{i + 1}/{len(jobs)}] {msg}", flush=True)


# --- analyse ----------------------------------------------------------------------------------------------------

def load_side(session: str, side: str, tag: str = "") -> dict | None:
    from ovfdb.score import asr, lanes, vad
    from ovfdb.score.segments import merge_vad_and_words
    d = PROC / session / (side + tag)
    if not (d / "face.json").exists() or not (d / "audio16.wav").exists():
        return None
    X, meta = lanes.load(d)
    fr = np.load(d / "frames.npz")
    f = meta["features"]
    audio = asr.load_audio_16k(d / "audio16.wav")
    env = envelope(audio)
    n = len(env)
    regions = vad.detect(d / "audio16.wav").regions
    words = asr.load_or_transcribe(d / "audio16.wav")
    lj = RAW / session / f"lanes_{side}.json"
    agent_id = json.loads(lj.read_text()).get("agent_id") if lj.exists() else None
    pts = fr["pts"].astype(np.float64)
    gaps = np.diff(pts[np.isfinite(pts)])
    return {
        "frame_gap_max_s": float(gaps.max()) if len(gaps) else None,
        "frame_gap_share": float(gaps[gaps > 0.2].sum() / max(gaps.sum(), 1e-9)) if len(gaps) else None,
        "session": session, "side": side, "agent_id": agent_id, "vendor": vendor_of(agent_id),
        "dur_s": n / GRID_HZ, "video_start_s": meta.get("video_start_s"), "native_fps": meta.get("native_fps"),
        "found_rate": meta.get("found_rate"), "env": env, "regions": regions,
        "segments": merge_vad_and_words(regions, words),
        "mouth": to_grid(pts, X[:, f.index("mouth_open")].astype(np.float64), n),
        "jaw": to_grid(pts, X[:, f.index("jawOpen")].astype(np.float64), n),
    }


def offsets(s: dict) -> dict:
    n = len(s["env"])
    mask = speech_mask(s["regions"], n)
    sp = np.flatnonzero(mask)
    out = {"speech_s": float(sum(e - b for b, e in s["regions"]))}
    lags, corr = corr_curve(s["mouth"], s["env"], mask)
    whole = peak_of(lags, corr)
    jaw = offset_s(s["jaw"], s["env"], mask)
    out["_curve"] = corr
    out["offset_s"], out["r"] = whole if whole else (None, None)
    from ovfdb.score.segments import merge_regions
    utt = []                                  # one estimate per utterance of 2 s or more: is the offset constant?
    for b, e in merge_regions(s["regions"], 0.5):
        if e - b >= UTTERANCE_MIN_S:
            o = offset_s(s["mouth"], s["env"], speech_mask([(b, e)], n, pad_s=0.3), min_speech_s=1.5)
            if o:
                utt.append(o[0])
    out["utterance_offsets_s"] = utt
    out["offset_jaw_s"] = jaw[0] if jaw else None
    if len(sp):
        cut = sp[len(sp) // 2]
        h1, h2 = mask.copy(), mask.copy()
        h1[cut:] = False
        h2[:cut] = False
        o1, o2 = offset_s(s["mouth"], s["env"], h1), offset_s(s["mouth"], s["env"], h2)
        out["offset_half1_s"], out["offset_half2_s"] = (o1[0] if o1 else None), (o2[0] if o2 else None)
        if o1 and o2:
            c1, c2 = np.flatnonzero(h1).mean() / GRID_HZ, np.flatnonzero(h2).mean() / GRID_HZ
            out["half_diff_s"] = o2[0] - o1[0]
            out["drift_s_per_min"] = (o2[0] - o1[0]) / max(c2 - c1, 1e-6) * 60.0
    return out


def mouth_curves(s: dict, onsets: list[float], shift_s: float, t: np.ndarray) -> np.ndarray:  # s needs "mouth" only
    """(n_onsets, len(t)) mouth opening around each onset minus its level 2.0–1.5 s before; the face track is
    read ``shift_s`` later than the sound (the offset correction)."""
    rows = []
    for on in onsets:
        idx = np.round((on + t + shift_s) * GRID_HZ).astype(int)
        ok = (idx >= 0) & (idx < len(s["mouth"]))
        row = np.full(len(t), np.nan)
        row[ok] = s["mouth"][idx[ok]]
        base = np.nanmean(row[(t >= -2.0) & (t < -1.5)]) if np.isfinite(row[(t >= -2.0) & (t < -1.5)]).any() else np.nan
        rows.append(row - base)
    return np.array(rows) if rows else np.empty((0, len(t)))


def cmd_analyse(a) -> None:
    from ovfdb.score import cues
    tag = "_webm" if a.prefer == "webm" else ""
    sessions = a.sessions or sorted(p.name for p in PROC.iterdir() if p.is_dir())
    t = np.round(np.arange(-2.0, 0.5 + 1e-9, 1 / GRID_HZ), 2)
    records, curves = [], {}
    for session in sessions:
        sides = {k: load_side(session, k, tag) for k in "ab"}
        if not all(sides.values()):
            continue
        end = max(v["dur_s"] for v in sides.values())
        for me, other in (("a", "b"), ("b", "a")):
            s = sides[me]
            rec = {k: s[k] for k in ("session", "side", "agent_id", "vendor", "dur_s", "video_start_s", "native_fps",
                                     "found_rate", "frame_gap_max_s", "frame_gap_share")}
            rec.update(offsets(s))
            for lim in (3.0, 5.0):
                ev = cues.mine_events(s["segments"], sides[other]["segments"], end, max_response_s=lim)
                rec[f"events_{int(lim)}s"] = ev.counts()
                if lim == 5.0:
                    partner_on = sorted(x.start for x in sides[other]["segments"] if not cues.is_backchannel(x))
                    rec["gaps_s"] = [min(o for o in partner_on if o > c - 1e-9) - c for c in ev.completes]
                    rec["pauses_s"] = [r - o for o, r in ev.incompletes]
                    rec["onsets_s"] = ev.onsets
            curves[(session, me)] = {"corr": rec.pop("_curve"), "mouth": s["mouth"], "onsets": rec["onsets_s"]}
            records.append(rec)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"sides{tag}.json").write_text(json.dumps(records, indent=1))
    np.savez(OUT / f"corr_curves{tag}.npz", **{f"{s}__{k}": v["corr"] for (s, k), v in curves.items()})
    report(records, curves, t)


def _med(x):
    x = [v for v in x if v is not None and np.isfinite(v)]
    return float(np.median(x)) if x else float("nan")


def report(records: list[dict], curves: dict, t: np.ndarray) -> None:
    vendors = [v for v in (*VENDORS, "unnamed") if any(r["vendor"] == v for r in records)]
    print(f"\n{len(records)} sides, {len({r['session'] for r in records})} sessions, "
          f"{sum(r['dur_s'] for r in records) / 60:.1f} side-minutes\n")
    print("| vendor | sides (count) | offset estimated (count) | median offset (s) | 10th–90th percentile of offset (s) | "
          "median correlation at the peak | halves agree within 0.08 s (count) | median abs. half difference (s) | "
          "mouth and jaw estimates agree within 0.08 s (count) | face found, median (share of frames) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for v in vendors:
        R = [r for r in records if r["vendor"] == v]
        O = [r for r in R if r.get("offset_s") is not None]
        off = np.array([r["offset_s"] for r in O])
        hd = [abs(r["half_diff_s"]) for r in O if r.get("half_diff_s") is not None]
        jj = [abs(r["offset_s"] - r["offset_jaw_s"]) for r in O if r.get("offset_jaw_s") is not None]
        pct = (f"{np.percentile(off, 10):+.2f} to {np.percentile(off, 90):+.2f}" if len(off) else "–")
        print(f"| {v} | {len(R)} | {len(O)} | {_med(off):+.2f} | {pct} | {_med([r['r'] for r in O]):.2f} | "
              f"{sum(h <= 0.08 for h in hd)} of {len(hd)} | {_med(hd):.2f} | {sum(x <= 0.08 for x in jj)} of {len(jj)} | "
              f"{_med([r['found_rate'] for r in R]):.3f} |")
    print("\n| vendor | recorded time (side-minutes) | onsets (count) | answered turn ends, answer within 3 s (count) | "
          "answered turn ends, answer within 5 s (count) | per side-minute at 5 s (count) | pauses (count) | "
          "median gap to the partner's answer (s) | median pause (s) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for v in vendors:
        R = [r for r in records if r["vendor"] == v]
        mins = sum(r["dur_s"] for r in R) / 60
        c3 = sum(r["events_3s"]["completes"] for r in R)
        c5 = sum(r["events_5s"]["completes"] for r in R)
        print(f"| {v} | {mins:.1f} | {sum(r['events_5s']['onsets'] for r in R)} | {c3} | {c5} | {c5 / mins:.2f} | "
              f"{sum(r['events_5s']['incompletes'] for r in R)} | {_med([g for r in R for g in r['gaps_s']]):.2f} | "
              f"{_med([p for r in R for p in r['pauses_s']]):.2f} |")
    lags = np.arange(-int(MAX_LAG_S * GRID_HZ), int(MAX_LAG_S * GRID_HZ) + 1) / GRID_HZ
    rng = np.random.default_rng(0)

    def pooled(keys):                                # peak of the mean correlation curve over sides
        return peak_of(lags, np.nanmean(np.array([curves[k]["corr"] for k in keys]), 0))

    def lead(keys, shift):                           # (t_1/2, n onsets, opening at the first sound, 0.3 s before)
        rows = [mouth_curves(curves[k], curves[k]["onsets"], shift, t) for k in keys if curves[k]["onsets"]]
        if not rows:
            return None, 0, float("nan"), float("nan")
        m = np.nanmean(np.vstack(rows), 0)
        return half_time(m, t), sum(len(r) for r in rows), m[int(np.argmin(np.abs(t)))], m[int(np.argmin(np.abs(t + 0.3)))]

    def ci(x):
        x = [v for v in x if v is not None]
        return f"{np.percentile(x, 2.5):+.2f} to {np.percentile(x, 97.5):+.2f}" if x else "–"

    print("\n| vendor | utterances of 2 s or more (count) | within 0.08 s of their side's median (share of utterances) | "
          "median spread inside a side (median absolute deviation, s) | sides with spread under 0.05 s (count) | "
          "sides with a frame gap over 0.2 s (count) | longest frame gap, worst side (s) |")
    print("|---|---|---|---|---|---|---|")
    for v in vendors:
        R = [r for r in records if r["vendor"] == v]
        U = [np.array(r["utterance_offsets_s"]) for r in R if len(r.get("utterance_offsets_s", [])) >= 3]
        near = np.concatenate([np.abs(u - np.median(u)) <= 0.08 for u in U]) if U else np.array([])
        mads = [float(np.median(np.abs(u - np.median(u)))) for u in U]
        gap = [r["frame_gap_max_s"] for r in R if r["frame_gap_max_s"] is not None]
        print(f"| {v} | {len(near)} | {near.mean() if len(near) else float('nan'):.2f} | {_med(mads):.2f} | "
              f"{sum(m < 0.05 for m in mads)} of {len(mads)} | {sum(g > 0.2 for g in gap)} of {len(gap)} | {max(gap):.2f} |")
    print("\n| vendor | sides (count) | offset from the pooled correlation (s) | 95 % interval (s) | correlation at the peak | "
          "onsets (count) | mouth half open before the first sound, as recorded (s) | 95 % interval (s) | "
          "same with the vendor's offset removed (s) | 95 % interval (s) | opening at the first sound (inner-lip gap / "
          "eye distance) | opening 0.3 s before (same unit) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in vendors:
        keys = [(r["session"], r["side"]) for r in records if r["vendor"] == v and np.isfinite(curves[(r["session"], r["side"])]["corr"]).any()]
        if not keys:
            continue
        off, r_peak = pooled(keys)
        raw, n_on, m0, m3 = lead(keys, 0.0)
        cor = lead(keys, off)[0]
        b_off, b_raw, b_cor = [], [], []
        for _ in range(N_BOOT):
            kk = [keys[i] for i in rng.integers(0, len(keys), len(keys))]
            o = pooled(kk)[0]
            b_off.append(o)
            b_raw.append(lead(kk, 0.0)[0])
            b_cor.append(lead(kk, o)[0])
        f = lambda x: "–" if x is None else f"{x:+.2f}"
        print(f"| {v} | {len(keys)} | {off:+.2f} | {ci(b_off)} | {r_peak:.2f} | {n_on} | {f(raw)} | {ci(b_raw)} | {f(cor)} | "
              f"{ci(b_cor)} | {m0:.3f} | {m3:.3f} |")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("prep", "analyse"):
        p = sub.add_parser(name)
        p.add_argument("--sessions", nargs="*")
        p.add_argument("--prefer", choices=("mp4", "webm"), default="mp4",
                       help="container to use when a side has both (webm results go to <side>_webm)")
        if name == "prep":
            p.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    (cmd_prep if a.cmd == "prep" else cmd_analyse)(a)


if __name__ == "__main__":
    main()
