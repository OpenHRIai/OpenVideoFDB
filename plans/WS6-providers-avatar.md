# WS6 — More providers + generation bucket (stretch)

**Depends on:** WS3 (contract, streamer), WS5 (judge). **Est.:** 4–6 h.
**Files:** `ovfdb/harness/providers/openai_realtime.py`,
`ovfdb/harness/providers/playwright_avatar.py`, `ovfdb/harness/web/*`,
`ovfdb/score/judge_generation.py`, `ovfdb/score/rubrics/generation_*.txt`,
`ovfdb/score/lanes.py`.

## 6a. OpenAI Realtime (2 h)
- WebSocket `wss://api.openai.com/v1/realtime?model=gpt-realtime` (and
  `gpt-realtime-mini`), `session.update` with `instructions=system_prompt`,
  `turn_detection: server_vad`, input 16 kHz? → OpenAI wants pcm16 @ 24 kHz;
  resample. Append audio with `input_audio_buffer.append`. Output
  `response.audio.delta` pcm16 24 kHz → recorder.
- Video: if the model accepts image items (`conversation.item.create` with
  `input_image`), send 1 fps frames; otherwise run A2A only and record
  `mode="a2a"`. Don't fake AV.

## 6b. Tavus CVI / Anam via headless Chromium (3–4 h) — the only route to generation scores
- Pattern from fugubook `session_runner.py` + `bridge.ts`
  (`docs/reference/fugubook-reuse.md`): Playwright Chromium with
  `--use-fake-device-for-media-stream --use-file-for-fake-video-capture=user.y4m --use-file-for-fake-audio-capture=user.wav`.
  Convert clip with ffmpeg: `-pix_fmt yuv420p user.y4m`, wav 48 kHz.
- A minimal page `harness/web/avatar.html` loads the vendor JS SDK (Tavus CVI
  conversation via Daily; Anam via their SDK/LiveKit), joins with
  `getUserMedia({audio,video})`, and records the remote participant with
  MediaRecorder (VP8+Opus WebM) streamed to Python over a WebSocket, plus
  `performance.now()` timestamps for first remote audio/video frame.
- Clock origin: the moment the page calls `getUserMedia` ≈ clip t=0 (the fake
  device starts playback at track creation). Log and subtract any join delay.
- Persona/system prompt via the vendor API before joining; LLM behind the
  avatar = the vendor's default (document which).
- Output: `agent.webm` → `agent.wav` (16 kHz) + `agent.mp4`.
- **Audio-video timing of the recording (measured 2026-11-23, `results/av_offset_source.md`; constants and checks
  in `ovfdb/score/av_timing.py`).** The recorder as built is within 13 to 20 ms of what Chrome displays for Tavus,
  Anam and HeyGen; `_webm_to_mp4`'s `-r 30` moves their 25 frames per second video a further 18 to 20 ms earlier.
  Not caused by the recorder: laptop load, start-up alignment, the AudioWorklet path against the MediaRecorder
  audio (within about 15 ms). `captureStream()` on the `<video>` element is not a different recording (same
  tracks, byte-identical file). One hazard: if Chrome has a sender capture time for the video frames,
  `MediaRecorder` stamps them with it and the recording stops following the display (seen on a local loopback
  only); `scripts/av_offset_probe.py` records per-frame presentation and capture times and a played-out
  recording beside the production one to detect it.
- **Recorder changes applied 2026-11-23** (runs from this date differ from the 363 stored ones in these three
  points only):
  1. `_webm_to_mp4` passes frame times through (`-fps_mode vfr -enc_time_base 1:1000` in place of `-r 30`): 0 ms
     shift on the 15 kept session WebMs, mid-call resolution changes included; frames repeating a neighbour's
     timestamp are dropped (16 to 49 per HeyGen file). New runs therefore lack the 18 to 20 ms conversion lead of
     the stored runs; `av_timing.chain_video_early_ms` accounts for it per run.
  2. `agent.webm` is kept beside `agent.mp4` (10 to 20 MB per clip).
  3. `web/av_probe.js`, loaded by `avatar.html`, writes the session's timing self-report into run meta as
     `av_timing` (share of frames with a sender capture time, video delay, receive buffers, stream ids,
     resolutions), and the provider writes `av_chain` (recorder and converter names).
  Free end-to-end check before paid runs: `uv run python scripts/avatar_recorder_selftest.py` (production page,
  driver and converter against a stubbed vendor SDK on localhost; passes with and without a 300 ms video delay).

## 6c. Generation judge (2 h)
- Rubrics verbatim from F.6.2–F.6.4 (`generation_preamble.txt`,
  `affect_match.txt`, `generation_fluency.txt`, per-category decomposed).
- Payload per F.6.1: SBS composite (user left / agent right; audio L/R) →
  frames at 8 fps, ≤ 600, 256 px wide, JPEG; plus text block. Judge must be
  vision-capable (gpt-4o, claude-sonnet-4-6, gemini-2.5-pro).
- Decomposed schema + consistency rules (`docs/protocol.md` §6).
- Optional evidence: run fugubook `extract_lanes.py` on `agent.mp4` and inject
  "agent head-nod / smile / gaze lanes in-window" lines into the text block
  (document as a deviation).

## Acceptance
- OpenAI Realtime A2A run on 10 clips scores end-to-end.
- One Tavus or Anam clip produces `agent.mp4` with the avatar visibly
  responding; generation judge returns valid decomposed JSON.
