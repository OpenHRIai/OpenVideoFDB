"""Per-utterance audio-video lag on the stored recordings (finer than the 10 s windows of av_offset_stored.py).

    uv run python scripts/av_offset_utterances.py      # -> runs/av_offset/stored/utterances.jsonl + printed summary

An utterance is a stretch of the party's sound (level above 0.01 on the 100 Hz grid, gaps under 0.7 s bridged) at
least 1.5 s long. Its lag is the peak of the cross-correlation between the audio level and jawOpen over the
utterance plus 1 s of margin either side (so the silence-to-speech and speech-to-silence transitions count),
searched within +-1 s; positive = the video is late. Kept when the peak correlation is at least 0.4.
Audio: the audio track of agent.mp4 for avatars (MediaRecorder path), the speaker's wav for people.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import av_offset_stored as S  # noqa: E402

G = S.GRID


def utterances(lv: np.ndarray, thr: float = 0.01, gap_s: float = 0.7, min_s: float = 1.5):
    on = lv > thr
    idx = np.flatnonzero(on)
    if len(idx) == 0:
        return []
    brk = np.flatnonzero(np.diff(idx) > gap_s * G)
    starts = np.concatenate([[idx[0]], idx[brk + 1]]); ends = np.concatenate([idx[brk], [idx[-1]]]) + 1
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s >= min_s * G]


def job(args):
    ven, row, npz, audio = args
    try:
        tr = np.load(npz)
        x = S.read_audio(Path(audio))
        lv = S.level(x)
        m = S.on_grid(tr["pts"], tr["jaw"], len(lv))
        out = []
        us = utterances(lv)
        for i, (s, e) in enumerate(us):
            a, b = max(0, s - G), min(len(lv), e + G)
            lag, pk = S.xcorr_lag(lv[a:b], m[a:b], G, 1.0)
            out.append({"vendor": ven, "row": row, "i": i, "n_utt": len(us), "start_s": s / G, "end_s": e / G,
                        "gap_before_s": (s - us[i - 1][1]) / G if i else None, "lag_ms": lag * 1000, "peak": pk})
        return out
    except Exception as e:  # noqa: BLE001
        return [{"vendor": ven, "row": row, "error": repr(e)}]


if __name__ == "__main__":
    jobs = []
    for ven, root in S.RUNS.items():
        for mp4 in sorted((REPO / root).glob("*/agent.mp4")):
            jobs.append((ven, mp4.parent.name, str(S.OUT / ven / f"{mp4.parent.name}.npz"), str(mp4)))
    for d in sorted((REPO / "runs/cues_people/nvidia_test").glob("*_speaker*")):
        v = Path(json.loads((d / "lanes/face.json").read_text())["video"])
        jobs.append(("people", d.name, str(S.OUT / "people" / f"{d.name}.npz"), str(v.with_suffix(".wav"))))
    U = []
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(job, jobs):
            U.extend(r)
    with open(S.OUT / "utterances.jsonl", "w") as f:
        for u in U:
            f.write(json.dumps(u) + "\n")
    print("errors", sum("error" in u for u in U))
    for ven in ("people", "heygen", "anam", "tavus"):
        u = [x for x in U if x["vendor"] == ven and "error" not in x and x["peak"] >= 0.4]
        v = np.array([x["lag_ms"] for x in u])
        rows = {}
        for x in u:
            rows.setdefault(x["row"], []).append(x["lag_ms"])
        multi = [np.array(z) for z in rows.values() if len(z) >= 2]
        within = np.sqrt(np.mean([z.var(ddof=1) for z in multi])) if multi else float("nan")
        rng = np.array([np.ptp(z) for z in multi])
        clipmed = np.array([np.median(z) for z in rows.values()])
        h, _ = np.histogram(v, bins=np.arange(-1000, 1001, 100))
        print(f"== {ven}: {len(u)} utterances in {len(rows)} clips; lag median [quartiles] {np.median(v):+.0f} [{np.percentile(v, 25):+.0f}, {np.percentile(v, 75):+.0f}] ms; "
              f"5th/95th {np.percentile(v, 5):+.0f}/{np.percentile(v, 95):+.0f}")
        print(f"   clip medians: median [quartiles] {np.median(clipmed):+.0f} [{np.percentile(clipmed, 25):+.0f}, {np.percentile(clipmed, 75):+.0f}] ms, SD {clipmed.std():.0f} ms")
        print(f"   within-clip SD between utterances (pooled, {len(multi)} clips with >= 2): {within:.0f} ms; range within a clip median {np.median(rng):.0f} ms, share of clips with range > 200 ms: {np.mean(rng > 200):.2f}")
        print(f"   share of utterances within 80 ms of the vendor median: {np.mean(np.abs(v - np.median(v)) < 80):.2f}; later than +200 ms: {np.mean(v > 200):.2f}; earlier than -300 ms: {np.mean(v < -300):.2f}")
        print("   histogram, -1000..+1000 in 100 ms bins:", h.tolist())
        first = np.array([x["lag_ms"] for x in u if x["i"] == 0]); later = np.array([x["lag_ms"] for x in u if x["i"] > 0])
        if len(first) and len(later):
            print(f"   first utterance of a clip {np.median(first):+.0f} ms (n={len(first)}), later ones {np.median(later):+.0f} ms (n={len(later)})")
