"""WS11: the pilot's offset and mouth-lead measures on people (Seamless test split), for a like-for-like reference.

Runs exactly the functions of ``scripts/fugubook_pilot.py`` on the participant videos of
``data/seamless/raw/naturalistic/test`` that have their own and their partner's audio:

    uv run python scripts/seamless_mouth_lead.py prep --workers 5    # 25 Hz face track + words per participant
    uv run python scripts/seamless_mouth_lead.py analyse             # -> data/fugubook/pilot/people_seamless.json

Events come from two sources, reported side by side:
  ``silero``  the avatar pipeline: Silero voice-activity regions + faster-whisper words on the participant's wav;
  ``shipped`` the voice-activity regions and word timings that Meta ships with the dataset.
A *turn start* is an onset of ``cues.mine_events`` (a real utterance after at least 1 s without one, partner's
answer limit 3 s as for people elsewhere); a *backchannel* is a one-word segment under 1 s with no own sound in
the second before it.  Intervals resample whole conversations.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fugubook_pilot as P

SPLIT = Path("data/seamless/raw/naturalistic/test")
TRACKS = Path("data/seamless/lanes25/test")
OUT = Path("data/fugubook/pilot")
BC_QUIET_S = 1.0             # a backchannel counts when its speaker made no sound for this long before it


def participants() -> list[tuple[str, str]]:
    """(file id, partner's file id) for every video whose own and partner's wav are present."""
    vids = {p.stem for p in (SPLIT / "video").glob("*.mp4")}
    wavs = {p.stem for p in (SPLIT / "audio").glob("*.wav")}
    by = defaultdict(list)
    for f in wavs:
        by[f.rsplit("_", 1)[0]].append(f)
    out = []
    for f in sorted(vids & wavs):
        partner = [g for g in by[f.rsplit("_", 1)[0]] if g != f]
        if len(partner) == 1:
            out.append((f, partner[0]))
    return out


def prep_one(fid: str) -> str:
    from ovfdb.score import asr, lanes
    d = TRACKS / fid
    try:
        asr.load_or_transcribe(SPLIT / "audio" / f"{fid}.wav")
        if not (d / "pts.npy").exists():
            lanes.extract(SPLIT / "video" / f"{fid}.mp4", d, fps=25, sync=False, extras=True)
            np.save(d / "pts.npy", np.load(d / "frames.npz")["pts"])
            (d / "frames.npz").unlink()             # keep the frame times only (disk)
    except Exception as e:  # noqa: BLE001
        return f"{fid}: FAILED {type(e).__name__}: {e}"
    return f"{fid}: ok"


def cmd_prep(a) -> None:
    ids = sorted({f for pair in participants() for f in pair})
    vids = {p.stem for p in (SPLIT / "video").glob("*.mp4")}
    todo = [f for f in ids if f in vids]
    print(f"{len(todo)} participants with video")
    with ProcessPoolExecutor(a.workers) as ex:
        for i, msg in enumerate(ex.map(prep_one, todo)):
            if "ok" not in msg or (i + 1) % 10 == 0:
                print(f"[{i + 1}/{len(todo)}] {msg}", flush=True)
    # the partner's words are needed too, even when the partner has no video
    from ovfdb.score import asr
    for f in ids:
        if f not in vids:
            asr.load_or_transcribe(SPLIT / "audio" / f"{f}.wav")


def segments_of(fid: str, source: str):
    """(segments, voice-activity regions) of one participant from the chosen source."""
    from ovfdb.data import seamless
    from ovfdb.score import asr, vad
    from ovfdb.score.segments import merge_vad_and_words
    wav = SPLIT / "audio" / f"{fid}.wav"
    if source == "silero":
        regions = vad.detect(wav).regions
        words = asr.load_or_transcribe(wav)
    else:
        regions = [(s.start, s.end) for s in seamless.read_vad(SPLIT / "metadata" / "vad" / f"{fid}.jsonl")]
        words = seamless.transcript_words(seamless.read_transcript(SPLIT / "metadata" / "transcript" / f"{fid}.jsonl"))
    return merge_vad_and_words(regions, words), regions


def backchannel_onsets(segs) -> list[float]:
    from ovfdb.score import cues
    out, prev_end = [], -np.inf
    for s in sorted(segs, key=lambda x: x.start):
        if cues.is_backchannel(s) and s.n_words == 1 and s.start - prev_end >= BC_QUIET_S:
            out.append(s.start)
        prev_end = max(prev_end, s.end)
    return out


def cmd_analyse(a) -> None:
    from ovfdb.score import asr, cues, lanes
    t = np.round(np.arange(-2.0, 0.5 + 1e-9, 1 / P.GRID_HZ), 2)
    lags = np.arange(-int(P.MAX_LAG_S * P.GRID_HZ), int(P.MAX_LAG_S * P.GRID_HZ) + 1) / P.GRID_HZ
    people = []
    for fid, partner in participants():
        d = TRACKS / fid
        if not (d / "pts.npy").exists():
            continue
        X, meta = lanes.load(d)
        f = meta["features"]
        pts = np.load(d / "pts.npy").astype(np.float64)
        env = P.envelope(asr.load_audio_16k(SPLIT / "audio" / f"{fid}.wav"))
        n = len(env)
        rec = {"file_id": fid, "conversation": fid.rsplit("_", 1)[0], "dur_s": n / P.GRID_HZ,
               "found_rate": meta.get("found_rate"),
               "mouth": P.to_grid(pts, X[:, f.index("mouth_open")].astype(np.float64), n)}
        for source in ("silero", "shipped"):
            segs, regions = segments_of(fid, source)
            psegs, _ = segments_of(partner, source)
            ev = cues.mine_events(segs, psegs, n / P.GRID_HZ, max_response_s=3.0)
            rec[source] = {"turn": ev.onsets, "backchannel": backchannel_onsets(segs)}
            if source == "silero":                   # the pilot's per-side checks, unchanged
                o = P.offsets({"env": env, "regions": regions, "mouth": rec["mouth"],
                               "jaw": P.to_grid(pts, X[:, f.index("jawOpen")].astype(np.float64), n)})
                rec["corr"] = o.pop("_curve")
                rec.update(o)
        people.append(rec)
    convs = sorted({r["conversation"] for r in people})
    by_conv = {c: [r for r in people if r["conversation"] == c] for c in convs}
    rng = np.random.default_rng(0)

    def lead(recs, source, kind, shift=0.0):
        rows = [P.mouth_curves(r, r[source][kind], shift, t) for r in recs if r[source][kind]]
        if not rows:
            return None, 0, float("nan")
        m = np.nanmean(np.vstack(rows), 0)
        return P.half_time(m, t), sum(len(x) for x in rows), float(m[int(np.argmin(np.abs(t)))])

    def pooled(recs):
        return P.peak_of(lags, np.nanmean(np.array([r["corr"] for r in recs if np.isfinite(r["corr"]).any()]), 0))

    def ci(x):
        x = [v for v in x if v is not None]
        return f"{np.percentile(x, 2.5):+.2f} to {np.percentile(x, 97.5):+.2f}" if x else "–"

    boots = [[r for c in rng.choice(convs, len(convs)) for r in by_conv[c]] for _ in range(P.N_BOOT)]
    off, r_peak = pooled(people)
    per = np.array([r["offset_s"] for r in people if r["offset_s"] is not None])
    print(f"\n{len(people)} participants, {len(convs)} conversations, {sum(r['dur_s'] for r in people) / 60:.1f} minutes; "
          f"face found on a median {np.median([r['found_rate'] for r in people]):.3f} of frames\n")
    print("| offset from the pooled correlation (s) | 95 % interval (s) | correlation at the peak | "
          "per participant: median offset (s) | 10th–90th percentile (s) | within 0.08 s of −0.08 s (share of participants) |")
    print("|---|---|---|---|---|---|")
    print(f"| {off:+.2f} | {ci([pooled(b)[0] for b in boots])} | {r_peak:.2f} | {np.median(per):+.2f} | "
          f"{np.percentile(per, 10):+.2f} to {np.percentile(per, 90):+.2f} | {np.mean(np.abs(per + 0.08) <= 0.08):.2f} |")
    halves = np.array([abs(r["half_diff_s"]) for r in people if r.get("half_diff_s") is not None])
    utt = [np.abs(np.array(r["utterance_offsets_s"]) - np.median(r["utterance_offsets_s"])) <= 0.08
           for r in people if len(r["utterance_offsets_s"]) >= 5]
    speech = np.array([r["speech_s"] for r in people])
    checks = {"speech_s_median": float(np.median(speech)), "halves_n": len(halves),
              "halves_within_008": int((halves <= 0.08).sum()), "utt_participants": len(utt),
              "utt_share_within_008": float(np.mean(np.concatenate(utt))),
              "utt_participants_70pct": int(sum(u.mean() >= 0.7 for u in utt)),
              "per_participant_within_008_of_pooled": int((np.abs(per - off) <= 0.08).sum()), "per_participant_n": len(per)}
    print("\n| speech per participant, median (s) | whole recording within 0.08 s of the pooled offset (participants) | "
          "two halves agree within 0.08 s (participants) | utterances within 0.08 s of their participant's median "
          "(share of utterances) | participants with at least 70 % of utterances that close (participants) |")
    print("|---|---|---|---|---|")
    print(f"| {checks['speech_s_median']:.0f} | {checks['per_participant_within_008_of_pooled']} of {len(per)} | "
          f"{checks['halves_within_008']} of {len(halves)} | {checks['utt_share_within_008']:.2f} | "
          f"{checks['utt_participants_70pct']} of {len(utt)} |")
    print("\n| events from | kind | events (count) | mouth half open before the first sound (s) | 95 % interval (s) | "
          "same with the pooled offset removed (s) | opening at the first sound (inner-lip gap / eye distance) |")
    print("|---|---|---|---|---|---|---|")
    summary = {"n_participants": len(people), "n_conversations": len(convs), "offset_s": off, "checks": checks,
               "per_participant": [{k: r.get(k) for k in ("file_id", "speech_s", "offset_s", "r", "offset_jaw_s",
                                                         "half_diff_s", "utterance_offsets_s")} for r in people],
               "rows": []}
    for source in ("silero", "shipped"):
        for kind in ("turn", "backchannel"):
            h, n_ev, m0 = lead(people, source, kind)
            hc = lead(people, source, kind, off)[0]
            interval = ci([lead(b, source, kind)[0] for b in boots])
            f2 = lambda x: "–" if x is None else f"{x:+.2f}"
            print(f"| {source} | {kind} | {n_ev} | {f2(h)} | {interval} | {f2(hc)} | {m0:.3f} |")
            summary["rows"].append({"source": source, "kind": kind, "n": n_ev, "half_open_s": h, "interval": interval,
                                    "half_open_offset_removed_s": hc, "opening_at_onset": m0})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "people_seamless.json").write_text(json.dumps(summary, indent=1))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prep").add_argument("--workers", type=int, default=5)
    sub.add_parser("analyse")
    a = ap.parse_args(argv)
    (cmd_prep if a.cmd == "prep" else cmd_analyse)(a)


if __name__ == "__main__":
    main()
