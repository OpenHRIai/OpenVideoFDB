"""Audio-video timing of avatar recordings: what the recording chain does to it, and checks for new runs.

Source: `results/av_offset_source.md` (2026-11-23; 363 stored recordings, 55 local loopback runs, 15 fresh
vendor sessions). Events are timed on the audio and the face is read from the video, so any scorer that pairs
the two (the cue judge of `ovfdb/score/cue_judge.py`, protocol section 11) depends on these facts:

1. The recording chain puts the picture slightly EARLY against the sound, by a constant per provider:
   the recorder (`MediaRecorder` on the raw remote tracks) is 13 to 20 ms early against what Chrome displays,
   and the WebM-to-MP4 conversion with `-r 30` moves 25 frames per second video a further 18 to 20 ms earlier.
   `chain_video_early_ms` returns the total. It is below the 100 ms step of the face tracks.
2. The rest of a recording's audio-video lag is what a Chrome viewer sees. It must not be "corrected" clip by
   clip to bring mouth and sound together: for HeyGen that removes about 100 ms of real lead (HeyGen does not
   send audio and video as one synchronised stream, so Chrome plays the audio about 89 ms later than the
   picture); for Tavus it removes lateness that is in the stream itself.
3. One condition breaks point 1. When Chrome has an estimate of the sender's capture time for the video
   frames, `MediaRecorder` stamps them with it, and the recorded picture is then early by the video's whole
   capture-to-display delay (hundreds of milliseconds are possible). This happened on a local loopback and for
   none of the three vendors on 2026-11-23. `flags` reports it for a run that carries the page's timing
   self-report (`av_timing` in the run meta, written by `ovfdb/harness/web/av_probe.js` for runs from
   2026-11-23; the summaries of `scripts/av_offset_vendor.py` have the same fields).

All functions are pure. Times are milliseconds; positive "early" = the picture precedes the sound it belongs to.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence

#: Production recorder against the display, ms the recorded picture is early: median over 5 sessions per vendor
#: (ranges 11 to 20, 9 to 19, 10 to 23). Keys are `AgentRun.provider` values.
RECORDER_EARLY_MS: dict[str, float] = {"heygen": 13.0, "anam": 13.0, "tavus_cvi": 20.0}

#: Conversion with `-r 30` on the vendors' 25 frames per second video, ms the picture is moved earlier:
#: median over 5 sessions per vendor, measured frame by frame (ranges 17 to 19, 16 to 20, 20 to 21).
#: Files converted with frame times passed through carry no conversion shift.
CONVERSION_R30_EARLY_MS: dict[str, float] = {"heygen": 18.0, "anam": 19.0, "tavus_cvi": 20.0}

#: Converter names. Runs from 2026-11-23 carry `av_chain.converter = "passthrough"` in their meta. Runs without
#: `av_chain` were converted by `_webm_to_mp4` with `-r 30`, except
#: files that kept the WebM's own frame times (91 Tavus and 1 Anam recording of 2026-10-17); tell the two apart
#: with `on_30fps_grid` on the file's frame times.
CONVERTER_R30 = "r30"
CONVERTER_PASSTHROUGH = "passthrough"

#: Share of presented frames with a sender capture time above which the recorder cannot be assumed to follow
#: the display (it was 0 in all 15 vendor sessions and 1 on the loopback control).
CAPTURE_TIME_SHARE_LIMIT = 0.05

#: Audio minus video jitter buffer, ms, above which an unsynchronised stream shows a lag of that size
#: (HeyGen: 89 ms; a person's own video and audio agree within about 25 ms).
UNSYNCED_BUFFER_GAP_LIMIT_MS = 40.0


def on_30fps_grid(frame_times_s: Sequence[float], tol_s: float = 2e-4) -> bool:
    """True when every frame interval is 1/30 s: the file went through the `-r 30` conversion."""
    t = list(frame_times_s)
    if len(t) < 3:
        return False
    return all(abs((b - a) - 1.0 / 30.0) <= tol_s for a, b in itertools.pairwise(t))


def converter_of(run_meta: dict | None, frame_times_s: Sequence[float] | None = None) -> str | None:
    """The converter behind a stored `agent.mp4`: the run's `av_chain.converter` when recorded, otherwise decided
    from the file's frame times; None when neither is available."""
    conv = ((run_meta or {}).get("av_chain") or {}).get("converter")
    if conv:
        return conv
    if frame_times_s is not None:
        return CONVERTER_R30 if on_30fps_grid(frame_times_s) else CONVERTER_PASSTHROUGH
    return None


def chain_video_early_ms(provider: str, converter: str | None) -> float | None:
    """Milliseconds by which the stored picture of an avatar run is early against what Chrome displayed, from the
    recording chain alone (recorder plus conversion). Add it to the video timestamps to undo the chain.
    None for a provider that was not measured or an unknown converter. Valid only while `flags` reports no
    capture-time stamping for the run."""
    if provider not in RECORDER_EARLY_MS or converter not in (CONVERTER_R30, CONVERTER_PASSTHROUGH):
        return None
    return RECORDER_EARLY_MS[provider] + (CONVERSION_R30_EARLY_MS[provider] if converter == CONVERTER_R30 else 0.0)


def flags(av_timing: dict | None) -> list[str]:
    """Warnings for one run from its timing self-report (`run.json` meta `av_timing`; fields as written by
    `scripts/av_offset_vendor.py::probe_summary` or a recorder's own report). Empty list = nothing to report.

    Fields read, all optional: `capture_time_share` (0..1) or `has_capture_time` (bool); `video_delay_ms`
    (presentation minus capture; a number or [median, 5th, 95th percentile]); `same_sync_group` (bool);
    `audio_jitter_buffer_ms`, `video_jitter_buffer_ms` (a number or [median, ...])."""
    if not av_timing:
        return ["no audio-video timing report for this run: the recorder's offset against the display is unchecked"]
    first = lambda v: v[0] if isinstance(v, (list, tuple)) and v else v
    out: list[str] = []
    share = av_timing.get("capture_time_share")
    if share is None and av_timing.get("has_capture_time") is not None:
        share = 1.0 if av_timing["has_capture_time"] else 0.0
    if share is not None and share > CAPTURE_TIME_SHARE_LIMIT:
        d = first(av_timing.get("video_delay_ms"))
        size = f"about {d:.0f} ms" if isinstance(d, (int, float)) else "an unmeasured amount"
        out.append(f"capture-time stamping: Chrome had a sender capture time for {100 * share:.0f} % of frames, so the "
                   f"recorded picture is early by the video's capture-to-display delay ({size}); the recording does "
                   "not show what was displayed")
    a, v = first(av_timing.get("audio_jitter_buffer_ms")), first(av_timing.get("video_jitter_buffer_ms"))
    if av_timing.get("same_sync_group") is False and isinstance(a, (int, float)) and isinstance(v, (int, float)) \
            and abs(a - v) > UNSYNCED_BUFFER_GAP_LIMIT_MS:
        lead = "ahead of" if a > v else "behind"
        out.append(f"unsynchronised playout: audio and video are not one synchronisation group and Chrome holds the "
                   f"audio {a:.0f} ms and the video {v:.0f} ms, so the picture is shown about {abs(a - v):.0f} ms {lead} "
                   "the sound; this is in what a viewer sees, not a recorder error")
    return out
