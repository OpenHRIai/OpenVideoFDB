"""Two follow-up checks for results/av_offset_source.md section 9 (no vendor cost).

    uv run python scripts/av_offset_followup.py passthrough   # the proposed converter on the 15 kept session WebMs
    uv run python scripts/av_offset_followup.py cues          # cue-judge scores with the chain's constant undone

`passthrough`: converts each kept `agent.webm` exactly as `_webm_to_mp4` does but with `-fps_mode vfr -enc_time_base 1:1000`
in place of `-r 30`, and compares every frame time with the WebM's (expected: the same frame times, also across the mid-call resolution
changes; frames that repeat their neighbour's timestamp are dropped). Output: runs/av_offset/followup/passthrough.jsonl.

`cues`: scores the three stored avatar runs with the default judge twice: as recorded, and with every question
moved by the chain's constant for that clip (`ovfdb.score.av_timing.chain_video_early_ms`; the stored picture is
early, so the judge reads the face that much earlier on the file's clock). Output: runs/av_offset/followup/cues.json.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
OUT = REPO / "runs/av_offset/followup"


def frame_times(path: Path) -> np.ndarray:
    import av
    with av.open(str(path)) as c:
        vs = c.streams.video[0]
        return np.array(sorted(float(p.pts * vs.time_base) for p in c.demux(vs) if p.pts is not None))


def passthrough() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    vf = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1"
    rows = []
    for webm in sorted((REPO / "runs/av_offset/vendor").glob("*/*/agent.webm")):
        mp4 = OUT / f"{webm.parent.parent.name}_{webm.parent.name}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-fflags", "+genpts", "-i", str(webm), "-vf", vf, "-fps_mode", "vfr", "-enc_time_base", "1:1000",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(mp4)]
        r = subprocess.run(cmd, capture_output=True, text=True, check=False)
        a, b = frame_times(webm), frame_times(mp4) if r.returncode == 0 else np.zeros(0)
        # each MP4 frame against the nearest WebM frame (frames sharing a timestamp are dropped by `-fps_mode vfr`)
        d = np.array([a[np.argmin(np.abs(a - x))] - x for x in b]) * 1000 if len(b) else np.zeros(1)
        dup = int((np.diff(a) == 0).sum())
        res = json.loads((webm.parent / "probe.json").read_text())
        widths = sorted({f[7] for f in res["frames"]})
        rows.append({"file": str(webm.relative_to(REPO)), "ok": r.returncode == 0, "stderr": r.stderr[-200:], "frames_webm": len(a),
                     "frames_mp4": len(b), "webm_frames_with_repeated_timestamp": dup, "shift_ms_median": float(np.median(d)), "shift_ms_max_abs": float(np.abs(d).max()), "widths_presented": widths})
        print(rows[-1]["file"].split("/")[-3:-1], rows[-1]["ok"], len(a), len(b), round(rows[-1]["shift_ms_median"], 2), round(rows[-1]["shift_ms_max_abs"], 2), widths)
        mp4.unlink(missing_ok=True)
    (OUT / "passthrough.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def cues() -> None:
    from ovfdb.schema import Segment
    from ovfdb.score import av_timing as A
    from ovfdb.score import cue_judge as J
    from ovfdb.score import lanes as L
    from ovfdb.score import pipeline, vad
    OUT.mkdir(parents=True, exist_ok=True)
    judge = J.Judge.load(REPO / "data/models/cue_judge_candor_avatar4_v2.npz")
    names = {"heygen": ("runs_nv/heygen_a2av", "heygen"), "anam": ("runs_nv/anam_a2av", "anam"), "tavus": ("runs_nv/tavus_av2av", "tavus_cvi")}
    res = {}
    for ven, (root, provider) in names.items():
        run_dir = REPO / root
        rows, _ = pipeline.iter_rows(run_dir, pipeline._resolve_manifest(run_dir, None))
        seen, as_rec, undone, shifts = set(), [], [], []
        for sample, clip_dir, _run in rows:
            if clip_dir in seen or not (clip_dir / "lanes/face.npy").exists():
                continue
            seen.add(clip_dir)
            face, _ = L.load(clip_dir / "lanes")
            seg = lambda wav: [Segment(start=a, end=b) for a, b in vad.detect(Path(wav)).regions]
            own = seg(clip_dir / "agent.wav")
            other = seg(sample.user_audio_path) if sample.user_audio_path and Path(sample.user_audio_path).exists() else None
            pts = np.load(REPO / f"runs/av_offset/stored/{ven}/{clip_dir.name}.npz")["pts"]
            early = A.chain_video_early_ms(provider, A.converter_of(None, pts))
            shifts.append(early)
            as_rec.append(J.score_track(face, own, other, judge))
            undone.append(J.score_track(face, own, other, judge, shift_s=-early / 1000.0))
        res[ven] = {"clips": len(as_rec), "chain_early_ms_median": float(np.median(shifts)),
                    "as_recorded": J.summarise(as_rec, judge), "chain_undone": J.summarise(undone, judge)}
        for task in J.TASKS:
            a, b = res[ven]["as_recorded"][task], res[ven]["chain_undone"][task]
            f = lambda r: "na" if r["auc"] is None else f"{r['auc']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]"
            print(f"{ven:>7} {task:>8} n+ {a['n_pos']:>4} n- {a['n_neg']:>4} | as recorded {f(a)} | chain undone {f(b)}", flush=True)
    (OUT / "cues.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"passthrough": passthrough, "cues": cues}[sys.argv[1]]()
