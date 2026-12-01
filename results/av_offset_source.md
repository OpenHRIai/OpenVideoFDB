# Source of the audio-video lag in the avatar recordings

Status on 2026-11-23: complete. Steps 1 and 2 (stored recordings and a local control) cost nothing; step 3
ran 15 fresh vendor sessions, 5 each for HeyGen, Anam and Tavus, 14.4 vendor-minutes in total. The Tavus
sessions ran on a second Tavus account with a different stock avatar from the stored runs (section 5).

## Summary

The avatar recordings in `runs_nv/heygen_a2av`, `runs_nv/anam_a2av` and `runs_nv/tavus_av2av` (121 clips
each) show the mouth moving out of step with the avatar's own sound. This note asks how much of that lag
comes from the recording chain (`ovfdb/harness/web/avatar.html`, `ovfdb/harness/providers/playwright_avatar.py`)
and how much from the vendors' streams.

**Answer: the recording chain contributes about −35 ms for every vendor (the picture about 35 ms too
early), constant to within about 10 ms. Everything else in the measured lag is in the stream as Chrome plays
it.** Lag of the picture behind the sound in milliseconds (ms), negative = picture early, relative to the
people in the same clips; intervals in section 5:

| Vendor | Stored lag, median [quartiles], ms | From our recording chain, ms | From the vendor's stream as Chrome plays it |
|---|---|---|---|
| HeyGen | −114 [−132, −100] | −31: conversion −18, recorder against display −13 | about −100 ms, constant; −89 ms of it because HeyGen does not send audio and video as one synchronised stream, so Chrome holds the audio 122 ms and the video 34 ms |
| Anam | −1 [−47, +28] | −32: conversion −19, recorder against display −13 | Chrome synchronises the two tracks to +8 to +25 ms at the median; the lag wanders while its buffers (about 300 ms) adapt |
| Tavus | −30 [−122, +419], changing between utterances | −40: conversion −20, recorder against display −20 | Chrome synchronises the two tracks to about 0 ms by Tavus's own clock; the late picture (+200 to +300 ms in 2 of 3 measurable utterances) is also in the displayed recording, so it is in Tavus's stream |

Findings:

1. **The production recorder records what Chrome displays, to within about 20 ms, for all three vendors.**
   A second recorder that stamps each frame when the page presents it, run beside the production one in the
   15 fresh sessions, differs from it by +13 ms for HeyGen and Anam and +20 ms for Tavus (range over all
   sessions +9 to +23 ms).
   This reverses the expectation set by the local control (finding 2): before step 3 the recorder's error was
   expected to equal the video's whole capture-to-display delay; after step 3 it is 13 to 20 ms.
2. **In a local control the same recorder does not follow the display.** When Chrome has an estimate of the
   sender's capture time, `MediaRecorder` stamps video frames with it and audio with local playout time:
   holding the video back 300 ms leaves the recording unchanged (58 to 69 ms early, 6 runs) while a viewer sees
   it about 280 ms late. In the 15 vendor sessions Chrome reported no capture time for any frame, and the
   recorder followed display timing. Why Chrome has no estimate for the vendors' streams was not determined.
3. **The WebM-to-MP4 conversion moves the video about 20 ms earlier** through its `-r 30` option when the
   stream runs at 25 frames per second, as all three vendors' do: −20 ms (range −21 to −16 ms, 15
   sessions, measured frame by frame). On the 30 frames per second control it moved the video later, +29 ms
   (range −1 to +61 ms, 55 runs). Without the option the conversion moves nothing (0 ms on a synthetic file).
4. **Machine load, start-up alignment and the two audio paths are not the cause.** Ten busy processes on
   the ten-core laptop changed the control result by 0 to 2 ms. `agent.wav` and the audio track of
   `agent.mp4` agree within about 15 ms in the stored recordings, except for 19 of 363 clips.
5. **Recording from the played-out `<video>` element with `captureStream()` changes nothing**: Chrome returns
   the same two tracks and the file is byte-identical to the current one.
6. **HeyGen's lag is real for a Chrome viewer and comes from missing synchronisation.** HeyGen sends audio and
   video with different stream ids, so Chrome does not align them and shows the picture about 89 ms ahead of
   the sound.
7. **Tavus's late picture is in Tavus's stream.** The recorder is 20 ms early against the display, and the
   utterances that read late in the production recording read late by the same amount in the displayed one.
   The evidence is thin: 3 measurable utterances in 5 sessions, with a different stock avatar.

## 1. Terms and sign

- **Lag**: time by which the video is behind the audio, in milliseconds (ms). Positive = the picture is
  late; negative = the picture is early.
- **Raw-track recording**: the production recording, a `MediaRecorder` on a `MediaStream` holding the
  remote video and audio tracks, written as WebM (`agent.webm`) and converted to `agent.mp4`.
- **AudioWorklet path**: the second capture of the remote audio as 16 kHz samples stamped on the page clock,
  which becomes `agent.wav`. The cue judge takes its events (speech starts and stops) from `agent.wav` and
  the face from the video of `agent.mp4`.
- **WebRTC**: the browser's real-time media transport. **RTP** (Real-time Transport Protocol) carries the
  media packets, each with a media timestamp; **RTCP** (RTP Control Protocol) sender reports tell the receiver
  which wall-clock time of the sender corresponds to a media timestamp.
- **Jitter buffer**: the receiver's buffer that holds audio or video briefly to smooth out irregular
  arrival. Chrome has one for audio and one for video.
- **Synchronisation group**: Chrome aligns an audio and a video track at playout only when the sender
  declares them part of the same stream (same stream id in the session description).
- **Video delay**: presentation time of a frame minus the sender's capture time of that frame, as Chrome
  estimates it (`presentationTime − captureTime` of `requestVideoFrameCallback`).
- **Audio delay**: the same for audio, from sender capture to local playout.
- **Played-out recording**: a recording in which a video frame is stamped when the page presents it.

## 2. Stored recordings (path: the 363 recordings of 2026-10-17 and 2026-10-18, no new runs)

Scripts: `scripts/av_offset_stored.py` (per-frame mouth track of every `agent.mp4`, lags),
`scripts/av_offset_utterances.py` (lag per utterance), `scripts/av_offset_people.py` (the same method on the
people in the NVIDIA clips), `scripts/av_offset_stored_summary.py`, `scripts/av_offset_cfr.py`. Per-clip
records: `runs/av_offset/stored/records.jsonl`, `utterances.jsonl`, `people_records.jsonl`; per-frame mouth
tracks under `runs/av_offset/stored/<vendor>/`.

Method. The mouth track is the `jawOpen` value of the face landmarker on every decoded frame at the frame's
own timestamp (not the 10 Hz grid of `ovfdb/score/lanes.py`). The lag is the peak of its cross-correlation
with the sound level on a 100 Hz grid, searched within 1 s either way, kept when the peak correlation is at
least 0.3. An utterance is a stretch of sound of at least 1.5 s; its lag is measured over the utterance plus
1 s either side and kept when the peak correlation is at least 0.4.

The values differ from section 4 of `results/cues_nvidia_generation.md` by a constant of the method (that
note reads +8 ms on people and −72 ms on HeyGen; this one −20 ms and −134 ms). Differences between
parties are what carries over; the people's value is the method's zero.

### 2.1 Lag per clip and per utterance

All values in ms. "Median [quartiles]" is the median and the 25th and 75th percentiles across clips or
utterances; n is the number of clips or utterances that passed the correlation threshold.

| Party | Whole clip, mouth behind the audio of `agent.mp4`, median [quartiles] (n clips) | Whole clip, mouth behind `agent.wav`, median [quartiles] (n clips) | Per utterance, median [quartiles] (n utterances in n clips) | Utterances within 80 ms of the party's median, % | Utterances later than +200 ms, % |
|---|---|---|---|---|---|
| People | not applicable (camera files) | −20 [−44, +2] (128 of 202) | −22 [−55, +10] (133 in 86) | 74 | 6 |
| HeyGen | −134 [−152, −120] (108 of 121) | −154 [−175, −138] (109) | −122 [−144, −85] (152 in 85) | 76 | 3 |
| Anam | −21 [−67, +8] (103 of 121) | −37 [−80, 0] (102) | −49 [−100, 0] (78 in 53) | 67 | 3 |
| Tavus | −50 [−142, +399] (113 of 121) | −87 [−157, +361] (113) | +104 [−102, +373] (61 in 48) | 8 | 41 |

Reading. The estimator has a failure rate of about one utterance in four on original camera footage
(people: 74 % within 80 ms). HeyGen has the same concentration as people around a value 100 to 115 ms
earlier: a constant shift. Anam sits 0 to 30 ms earlier than people with slightly more spread (67 %). Tavus
is different in kind: 8 % of utterances lie within 80 ms of its median and 41 % are later than +200 ms.

### 2.2 The two audio paths against each other

Waveform cross-correlation of `agent.wav` with the audio track of `agent.mp4`; negative = the sound is
earlier in `agent.mp4`.

| Vendor | Offset, ms, median [quartiles] (n clips) | Clips beyond 50 ms, count | Largest offset, ms | Change of the offset across 10 s windows within a clip, ms, median (largest) |
|---|---|---|---|---|
| HeyGen | −14 [−24, −14] (121) | 4 | −361 | 0 (176) |
| Anam | −14 [−18, −6] (114) | 10 | −281 | 0 (267) |
| Tavus | −9 [−24, −3] (114) | 5 | −147 | 0 (208) |

The two paths agree within about 15 ms. The 19 exceptions are all in one direction (`agent.wav` late), which
is what the queueing rule of `ovfdb/harness/recorder.py` produces after a stall: a chunk that arrives late
pushes everything after it. These clips can be corrected from the measured offset.

### 2.3 Drift and change within a clip

A constant shift per clip would point at start-up alignment, a steady drift at clock or frame-rate handling,
a wandering lag at delays that change during the call.

| Party | Range of the utterance lags within a clip, ms, median (n clips with at least 2 utterances) | Clips with a range above 200 ms, % | Spread (standard deviation) of the lag across 10 s windows within a clip, ms, median (n clips) |
|---|---|---|---|
| People | 54 (30) | 37 | 21 (55) |
| HeyGen | 78 (41) | 20 | 78 (63) |
| Anam | 93 (17) | 29 | 200 (55) |
| Tavus | 423 (9) | 89 | 349 (61) |

No steady drift was found: the fitted slopes have both signs within every vendor. HeyGen is a constant per
clip. Tavus changes by hundreds of milliseconds between utterances of one clip (only 9 clips have two
measurable utterances; the 10 s windows of 61 clips agree). Anam lies between; much of its spread is at the
level the estimator shows on people.

For Tavus the median lag also moved with the time of recording: +206, −105, −86 and +85 ms in the four
successive quarters of the recording session (about 30 clips each).

### 2.4 Start-up times, frame timing and the conversion

- Rank correlations of the per-clip lag with `first_video_s`, `first_audio_s`, `recorder_start_s`, the join
  time, the streamer's drift, the number and total length of frame gaps and the largest frame interval are
  all between −0.27 and +0.27, except the amount of speech for Anam (+0.43). None explains the lag.
  `recorder_start_s` is 5 to 7 ms after clip start in every run.
- `r_frame_rate=2000/1` reported by ffprobe is not a fault. 91 Tavus files and 1 Anam file, recorded before
  about 12:47 local time on 2026-10-17, were converted without the `-r 30` option and keep the WebM's own
  frame times at 1 ms resolution (about 25 frames per second, intervals mostly 36 to 44 ms). ffprobe's
  `r_frame_rate` is its guess of a base rate that fits such irregular stamps; the average rate is
  24.9 frames per second. The other 271 files are on an exact 30 frames per second grid.
- What `-r 30` does: ffmpeg places output frame n at n/30 s by counting frames and duplicates or drops a
  frame only after the input has slipped by more than about one frame. Re-applying it to the 91 Tavus
  files that kept their frame times moves a frame by +2 ms at the median file, with a range of 55 ms
  within a file, and by more than 40 ms in 12 of the 91 files (largest +206 ms)
  (`runs/av_offset/cfr/tavus.jsonl`).
- The time of the resolution change (427×240 to 1280×720) cannot be recovered from the stored files: every
  frame was scaled and padded to 1280×720 and the WebM was deleted. Not determined.

## 3. Control with known timing (path: local loopback, same page code, same headless Chrome, same converter)

Scripts: `scripts/av_offset_page.html` (a copy of `avatar.html`; the original capture code is unchanged,
with a loopback sender and probes added), `scripts/av_offset_probe.py` (subclass of `PlaywrightAvatar`: same
Chrome launch, same WebSocket protocol, same `_webm_to_mp4`, run under the production
`streamer.stream_sample`), `scripts/av_offset_flash.py` (measurement),
`scripts/av_offset_loopback_matrix.sh` and `scripts/av_offset_loopback_matrix2.sh` (the conditions). Raw
files and per-event records: `runs/av_offset/loopback/<condition>/r<nn>/` and
`runs/av_offset/loopback/flash_records.jsonl`.

Design. Inside the page, one peer connection sends to another over localhost. The source is a canvas that
turns white for 100 ms at each whole second of an audio clock, and a 30 ms tone burst at each whole second.
Each run lasts 40 s (about 38 flashes). The lag is the first white frame minus the first loud sample, on
the file's own timestamps. Encoded frames can be held back before sending, by a fixed time or by a random
time (jitter), separately for video and audio. "One group" means the two tracks are sent as one stream, so
Chrome synchronises them; "separate" means no synchronisation. Three recordings are compared: the source
recorded directly with `MediaRecorder` (no WebRTC), the raw-track recording after WebRTC (production), and the
played-out recording (section 4).

The source recorded directly reads −45 ms (range −46 to −33 ms over 55 runs). Whether these 45 ms belong
to the test source or to `MediaRecorder` could not be separated; all values below are relative to it. Single
events scatter by 5 ms (standard deviation within a run) in the raw-track recording.

### 3.1 Lag added by the chain, relative to the source

All values in ms: median over the runs [smallest, largest]. "Not recorded" = the played-out recorder was
added for the second set of runs only.

| Condition | Runs | Raw-track WebM (production, before conversion) | Raw-track MP4 (production, as stored) | Played-out WebM | Audio jitter buffer, video jitter buffer, mean ms |
|---|---|---|---|---|---|
| No added delay, one group | 5 + 3 | −61 [−65, −53]; −66 [−306, −61] | −32 [−54, −26]; −47 [−276, −31] | +8 [−51, +26] | 30, 36 |
| No added delay, separate | 5 + 3 | −61 [−62, −54]; −63 [−64, −62] | −36 [−60, −14]; −45 [−63, −33] | −32 [−34, −29] | 30, 9 |
| Laptop under load (10 busy processes), one group | 3 | −63 [−74, −57] | −48 [−62, −30] | not recorded | 30, 31 |
| Laptop under load, separate | 3 | −61 [−61, −61] | −44 [−60, −31] | not recorded | 30, 9 |
| Video held 300 ms, separate | 3 + 3 | −63 [−66, −60]; −59 [−69, −58] | −7 [−29, −5]; −29 [−36, −23] | +277 [+276, +280] | 30, 9 |
| Video held 300 ms, one group | 3 + 3 | −249 [−255, −244]; −250 [−252, −247] | −193 [−217, −192]; −219 [−219, −214] | +87 [+85, +109] | 172, 9 |
| Video held 0 to 300 ms at random, separate | 3 + 3 | −61 [−64, −61]; −57 [−63, −54] | −60 [−63, −41]; −28 [−29, −17] | +277 [+273, +287] | 30, 95 |
| Video held 0 to 300 ms at random, one group | 3 + 3 | −241 [−263, −223]; −227 [−239, −220] | −213 [−234, −210]; −211 [−219, −186] | +116 [+111, +124] | 160, 105 |
| Audio held 300 ms, separate | 3 + 3 | −370 [−370, −366]; −367 [−386, −367] | −344 [−346, −339]; −347 [−356, −334] | −335 [−339, −318] | 35, 9 |
| Audio held 300 ms, one group | 3 | −361 [−371, −360] | −340 [−368, −332] | not recorded | 33, 221 |

Where two values are given, they are the first and the second set of runs.

Reading.

- The raw-track recording moves with the audio delay only. Audio held 300 ms: the recorded video becomes
  about 305 ms earlier. Video held 300 ms, or jittered by up to 300 ms, with no synchronisation: no change
  (−63 and −61 ms against −61 ms). The per-frame records confirm the mechanism: with the video held
  300 ms the presentation time of a frame is 325 ms after its estimated capture time (23 to 28 ms without
  holding), while the frame intervals in the WebM follow the capture times.
- With no added delay the recorded video is 61 ms early: the audio passes a 30 ms jitter buffer and a
  34 ms playout stage that the video timestamps do not include.
- When the two tracks are in one group and the video arrives late, Chrome delays the audio to match (audio
  jitter buffer 160 to 172 ms). The raw-track recording then shows the video *earlier* by that amount
  (−250 ms), the opposite of what happened on screen (+87 ms and still converging after 40 s).
- One run of 55 (no added delay, one group) recorded −306 ms in the raw-track file while the played-out
  file of the same run read −51 ms. It coincided with another analysis job on the machine. The cause was
  not determined; the estimate of the sender's clock is the likely place.
- Conversion: MP4 minus WebM is +29 ms at the median (quartiles 18 to 32 ms, range −1 to +61 ms, 55 runs).
  It is 0 ms when the video is the first stream in the WebM and 20 to 60 ms when the audio starts first.
- `agent.wav` against the audio of `agent.mp4`: −9 ms (quartiles −20 to +2 ms), except 6 of the 24 runs with
  the video held back (5 with a fixed 300 ms, 1 with a random delay), where the WebM's time zero was set by a video frame captured before the recorder
  started and the audio sits about 300 ms later in the file. The stored recordings show no offset in that
  direction (section 2.2).

### 3.2 What the stored lag is made of

From the control, for a recording as stored (`agent.mp4`), when Chrome has an estimate of the sender's
capture time (it had none in the vendor sessions of section 5, where the recorded video follows the
display instead):

    stored lag = alignment in the sender's stream − audio delay + conversion shift
    lag a Chrome viewer sees = stored lag − conversion shift + video delay

"Alignment in the sender's stream" is the lag between picture and sound by the sender's own timestamps,
including any lag in the content itself. The recorder's contribution is the conversion shift minus the video
delay.

| Term | Size in the control | Size in the vendor recordings |
|---|---|---|
| Conversion shift (`-r 30`), ours | +29 ms, range −1 to +61 ms (55 runs); 0 ms without the option | −20 ms, range −21 to −16 ms (15 fresh sessions) for files on the 30 frames per second grid (271 stored files); 0 ms for the 92 converted without it |
| Audio delay, part of what the viewer hears | 61 ms on localhost | audio jitter buffer 122 ms (HeyGen), 297 ms (Anam), 152 ms (Tavus) (section 5.2) |
| Video delay, missing from the recording, ours | 20 to 28 ms on localhost without synchronisation, 68 to 84 ms with it; 325 ms with the video held 300 ms | the mechanism did not occur for any vendor: recorder 13 to 20 ms early against the display (section 5.1) |
| Machine load, ours | 0 to 2 ms | none expected |
| Start-up alignment, ours | within 10 ms | `recorder_start_s` 5 to 7 ms |

## 4. Candidate recorder change, tested on the control

1. **`captureStream()` on the `<video>` element** (the change proposed at the outset): no effect. The
   element's stream holds the same two track ids as the raw stream and the resulting WebM is byte-identical
   (`cmp`) to the production one.
2. **Played-out recorder** (in `scripts/av_offset_page.html`, not in `avatar.html`): each frame the element
   presents is drawn to a canvas inside its `requestVideoFrameCallback`, and the canvas is recorded together
   with the raw audio track. A frame is then stamped when it is shown. On the control it follows the
   displayed timing in every condition (table 3.1): −32 ms with nothing added, +277 ms with the video
   held 300 ms and no synchronisation, +87 ms when Chrome synchronises. Single events scatter by 20 ms
   (standard deviation within a run) against 5 ms for the raw-track recording, because frames are stamped
   at display refreshes. The audio is the same track in both recordings.
3. **Keeping the raw-track recording and logging the per-frame presentation and capture times** gives the
   same information without re-encoding through a canvas: the displayed time of a frame is its recorded
   time plus the video delay logged for it. The probe page logs these for every presented frame.

Independently of the choice: keep `agent.webm`, and convert without `-r 30` (pass the WebM's frame times
through), which removes the conversion shift.

## 5. Fresh vendor sessions (path: real vendor, real WebRTC, the production driver in headless Chrome)

Scripts: `scripts/av_offset_probe.py vendor` (recording), `scripts/av_offset_vendor_sessions.sh` and
`scripts/av_offset_tavus_alt.py` (the session lists), `scripts/av_offset_vendor.py` (analysis),
`scripts/av_offset_cfr.py` (conversion shift). Raw files per session under
`runs/av_offset/vendor/<vendor>/<clip>/`: `agent.webm` and `agent.mp4` (production recorder), `agent_played.webm`
and `.mp4` (played-out recorder), `agent.wav`, `probe.json` (every presented frame's presentation, arrival and
media timestamps; `getStats()` samples four times a second; stream ids from the session description),
`events.jsonl`, `run.json`. Per-session records: `runs/av_offset/vendor/records.jsonl`,
`runs/av_offset/cfr/vendor_sessions.jsonl`.

Sessions: 4 clips of 54 to 56 s and one repeat of the first, per vendor, on 2026-11-23; 15 of 15 completed
without errors. Vendor time used (joining plus recording): 14.4 minutes, of about 20 approved.

Tavus: the account of the stored runs was out of credits. The sessions ran on a second account
(`TAVUS_API_KEY_ALT`), whose plan does not include the avatar of the stored runs ("Helen - Casual", model
phoenix-4.5). They used another stock avatar of the same model ("Brooke", phoenix-4.5) and a persona created
on that account with the harness's own settings. Transport and pipeline are the same; the face is not.

### 5.1 Recorder against display

All values in ms: median over the 5 sessions [smallest, largest].

| Quantity | HeyGen | Anam | Tavus |
|---|---|---|---|
| Same picture in the played-out recording minus the production recording (cross-correlation of the two mouth tracks) | +13 [+11, +20] | +13 [+9, +19] | +20 [+10, +23] |
| Frames for which Chrome reported a sender capture time, % | 0 | 0 | 0 |
| Conversion: frame time in `agent.mp4` minus in `agent.webm`, frame by frame | −18 [−19, −17] | −19 [−20, −16] | −20 [−21, −20] |
| Lag against `agent.wav` minus lag against the audio of `agent.mp4` | −13 [−21, −13] | −2 [−9, +31] | −8 [−11, +17] |

The played-out recorder stamps a frame at a display refresh after it is presented, so part of its difference
from the production recorder is its own latency; the production recorder is at most 13 to 20 ms early against
the display. The capture-time stamping seen in the control (section 3) did not occur: Chrome had no
capture-time estimate for these streams.

The conversion shift has the opposite sign from the control (+29 ms) because the vendors send 25 frames per
second and the control sent 30: placing 25 frames per second on a 30 per second grid moves a frame earlier by
up to one grid step. Within a file the shift ranges over about 30 ms (5th to 95th percentile).

### 5.2 Receive side

All values in ms: median over the 5 sessions [smallest, largest], each session summarised by its own median.

| Quantity | HeyGen | Anam | Tavus |
|---|---|---|---|
| Audio and video sent as one synchronisation group | no (one stream id per track) | yes | yes |
| Audio jitter buffer | 122 [112, 163] | 297 [211, 329] | 152 [123, 337] |
| Video jitter buffer | 34 [29, 37] | 343 [212, 360] | 121 [81, 163] |
| Audio minus video jitter buffer | +89 [+75, +126] | −14 [−63, −1] | +50 [+2, +174] |
| Arrival to presentation of a video frame | 60 [55, 64] | 354 [215, 368] | 185 [164, 273] |
| Round-trip time to the media server | 22 [14, 31] | 182 [149, 197] | 38 [33, 44] |
| Video shown newer than audio played, by the sender's clock (`estimatedPlayoutTimestamp`), session medians | not reported | +8 to +25 | −34 to +9 |
| The same, widest 5th to 95th percentile within a session | not reported | −98 to +412 | −107 to +261 |
| Change of the video's delay within a session, 95th percentile above its floor | 58 [51, 60] | 308 [187, 418] | 178 [158, 308] |
| Change of the audio's delay within a session, 95th percentile above its floor | 42 [24, 95] | 172 [92, 509] | 391 [159, 501] |
| Video resolution | 1280×720 throughout | starts 576×384, switches to 1152×768 between 8 s and 34 s | starts 640×357 (4 of 5 sessions), reaches 960×536 at 6 s and 1280×714 at 7 s in 3 sessions |
| Video packets lost per session; freezes per session | 396 [253, 485]; 9 [4, 17] | 0 [0, 72]; 0 [0, 1] | 206 [99, 450]; 1 [0, 3] |

### 5.3 Lag of the mouth behind the sound in the fresh sessions

Relative to the people's −20 ms. The mouth estimator fails on about one utterance in four (section 2.1) and
the avatars speak little in these clips, so whole-session values for Anam and Tavus are indicative only: where
the production and the displayed recording of one session disagree by hundreds of milliseconds (Tavus, 2
sessions), the estimator has picked different peaks, since the same picture sits only 10 to 23 ms apart in
the two files (section 5.1).

| Quantity, ms | HeyGen | Anam | Tavus |
|---|---|---|---|
| Production recording `agent.mp4` (as stored), median over 5 sessions [smallest, largest] | −133 [−171, −123] | +22 [−68, +899] | −90 [−223, +694] |
| Production recording `agent.webm`, median [smallest, largest] | −117 [−147, −108] | +43 [−59, +910] | −3 [−87, +708] |
| Played-out recording (as displayed), median [smallest, largest] | −100 [−140, −98] | +42 [−52, +949] | +19 [−65, +333] |
| Measurable utterances (peak correlation at least 0.4) in the 5 sessions, count | 7 | 7 | 3 |
| Utterance lags, production recording | median −120, quartiles −143 to −103 | median +94, quartiles +53 to +218 | +7, +196, +289 |
| Utterance lags, played-out recording | median −89, quartiles −120 to −66 | median +88, quartiles +38 to +230 | +27, +215, +316 |
| As displayed plus (audio minus video jitter buffer): what remains once Chrome's unsynchronised buffering is removed | −14 [−28, −9] | not applicable (Chrome synchronises) | not applicable (Chrome synchronises) |

The fresh HeyGen sessions reproduce the stored recordings (stored −114, quartiles −132 to −100; fresh −133,
range −171 to −123). The Tavus utterances that read late in the production recording (+196 and +289 ms)
read late by the same amount in the displayed one (+215 and +316 ms).

### 5.4 Attribution per vendor

All values in ms, relative to the people's −20 ms. "Before" is the state after steps 1 and 2; "after" includes
step 3. The chain's total is the conversion plus the recorder against the display.

| Vendor | Stored lag, whole clip | Our recording chain, before | Our recording chain, after | Vendor's stream as Chrome plays it, after | Not determined |
|---|---|---|---|---|---|
| HeyGen | −114 [−132, −100], constant per clip | conversion +29 (range −1 to +61) plus the video's capture-to-display delay, size unknown | −31: conversion −18 [−19, −17], recorder against display −13 [−20, −11]; a further −13 [−21, −13] when events are taken from `agent.wav` | −100 [−140, −98]: Chrome's unsynchronised buffering −89 [−126, −75], remainder as sent −14 [−28, −9] | whether HeyGen's own player or another browser shows the same 89 ms |
| Anam | −1 [−47, +28], spread near the method's noise | conversion +29 (range −1 to +61) plus the video's capture-to-display delay, size unknown | −32: conversion −19 [−20, −16], recorder against display −13 [−19, −9]; `agent.wav` −2 [−9, +31] | Chrome aligns the tracks to +8 to +25 at the session median; excursions of −98 to +412 within a session while the 300 ms buffers adapt on a path with 182 ms round-trip time | the lag in Anam's own content: 7 utterances are too few |
| Tavus | −30 at the median, −122 to +419 between quartiles, changes between utterances | conversion +2 at the median plus the video's capture-to-display delay, size unknown | −40: conversion −20 [−21, −20] (0 for the 91 stored files converted without `-r 30`), recorder against display −20 [−23, −10]; `agent.wav` −8 [−11, +17] | Chrome aligns the tracks to −34 to +9 at the session median; the audio buffer swings by up to 500 ms within a session; late picture of +200 to +300 in 2 of 3 utterances, present in the displayed recording too | how often and by how much the picture is late: 3 utterances, a different avatar; whether the lateness is in the rendered lips or in Tavus's timestamps |

## 6. What remains open

- Why Chrome has a capture-time estimate on the local control and none for the three vendors' streams.
- The size and frequency of the late picture in Tavus's stream, and the lag in Anam's own content: both need
  more utterances than these 15 sessions hold, or a better estimator than mouth opening against sound level.
- Whether a viewer outside headless Chrome (another browser, the vendor's own player) sees HeyGen's 89 ms.

## 7. Recommendation

- **Recorder.** Before step 3: change it, because it was expected to miss the video's whole
  capture-to-display delay. After step 3: it is within 13 to 20 ms of the display for all three vendors and
  need not change for timing. Three changes are still warranted: convert without `-r 30` (removes the 20 ms
  shift), keep `agent.webm`, and store the per-frame presentation records and `getStats()` samples with every
  run (the probe page `scripts/av_offset_page.html` does both; `avatar.html` is untouched). The per-frame
  records are what reveals the capture-time case of the control if a vendor or a Chrome version triggers it.
- **Stored recordings.** Before: could not be corrected clip by clip; re-recording likely. After: none of the
  363 recordings needs re-recording. Their lag is what Chrome shows, less a constant from recorder and
  conversion that can be added back to the video timestamps: +31 ms for HeyGen, +32 ms for Anam, +40 ms for the
  30 Tavus files on the 30 frames per second grid and +20 ms for the other 91. The 19 clips whose `agent.wav`
  is late by more than 50 ms can be corrected from `wav_vs_mp4_ms` in `runs/av_offset/stored/records.jsonl`.
- **The per-clip correction in section 4 of `results/cues_nvidia_generation.md`** moves each clip so that mouth
  and sound coincide. The offsets it removes are, to within about 35 ms, what a Chrome viewer sees. The
  as-recorded scores (Anam 0.57, Tavus 0.55, HeyGen 0.56 for the bid, CANDOR judge) are therefore the ones
  that describe the avatars as viewed; the corrected scores (0.63, 0.65, 0.52) describe them with their
  audio-video lag removed. For HeyGen most of the lag is Chrome's unsynchronised playout of a stream that
  HeyGen does not group, for Tavus it is in the stream itself, and for Anam the per-clip offsets are mostly
  estimator noise and buffer excursions.

## 8. Limits

- The control runs on localhost: it identifies mechanisms and their sign, not the size of the delays on a
  real network. Its main mechanism (video stamped with the sender's capture time) did not occur in the 15
  vendor sessions.
- Five sessions per vendor, one day, one network location, headless Chrome on one laptop. The Tavus sessions
  used a different stock avatar (same model) and account from the stored runs.
- The mouth-against-sound estimator fails on about one utterance in four; medians and shares are reliable,
  single values are not.
- The control's source reads −45 ms when recorded directly; an error of that size common to every
  `MediaRecorder` recording would not show in the relative values.
- The audio a viewer hears passes the output device after the point where it is recorded (34 ms in the
  control), and the picture passes the display. Neither is in any recording here.
- NVIDIA clips and frames were processed locally only.

## 9. Follow-up: what was recorded in the repository, and two further checks

Recorded for future evaluations:

- `ovfdb/score/av_timing.py` (tests in `tests/test_av_timing.py`): the chain's constant per vendor and converter
  (`chain_video_early_ms`), detection of the converter from a file's frame times (`on_30fps_grid`,
  `converter_of`), and `flags`, which turns a session's timing report into warnings (capture-time stamping;
  unsynchronised playout). On the 15 sessions of section 5 it reports unsynchronised playout for the 5 HeyGen
  sessions and nothing for Anam and Tavus; on the control runs it reports capture-time stamping.
- `docs/protocol.md` section 11 (rules for scoring), `plans/WS6-providers-avatar.md` section 6b (recorder),
  `STATUS.md`, and section 4 of `results/cues_nvidia_generation.md` (the open question there is closed).
- The production recorder, changed on 2026-11-23 after the checks below (`ovfdb/harness/web/avatar.html`, new
  `ovfdb/harness/web/av_probe.js`, `ovfdb/harness/providers/playwright_avatar.py`): the conversion passes frame
  times through, `agent.webm` is kept, and every run's meta carries `av_timing` (the page's timing self-report)
  and `av_chain` (recorder and converter names). Runs from this date lack the 18 to 20 ms conversion lead of the
  363 stored runs.

Checks (script `scripts/av_offset_followup.py`, records under `runs/av_offset/followup/`):

**Converter without `-r 30`** (path: the 15 kept session WebMs, converted as `_webm_to_mp4` does but with
`-fps_mode vfr -enc_time_base 1:1000`). All 15 convert; every frame keeps its time (largest difference 1 ms), across the mid-call
resolution changes of Anam and Tavus. Frames that repeat their neighbour's timestamp are dropped: 16 to 49 per
HeyGen file (of about 1,300 to 1,400), none for Anam and Tavus.

**Cue scores with the chain's constant undone** (path: the 363 stored recordings, default judge trained on
CANDOR, every question read 20 to 40 ms earlier on the file's clock). AUC with 95 % interval; n is true events
/ non-events.

| Question | Vendor | n | As recorded | Chain's constant undone |
|---|---|---|---|---|
| Bid before a long utterance | HeyGen | 263 / 312 | 0.559 [0.518, 0.606] | 0.534 [0.486, 0.582] |
| Bid before a long utterance | Anam | 197 / 227 | 0.571 [0.517, 0.624] | 0.562 [0.510, 0.619] |
| Bid before a long utterance | Tavus | 215 / 218 | 0.553 [0.503, 0.603] | 0.515 [0.469, 0.568] |
| Turn end against mid-turn | HeyGen | 89 / 89 | 0.570 [0.495, 0.639] | 0.560 [0.487, 0.628] |
| Turn end against mid-turn | Anam | 75 / 75 | 0.570 [0.473, 0.677] | 0.554 [0.457, 0.655] |
| Turn end against mid-turn | Tavus | 50 / 50 | 0.621 [0.539, 0.717] | 0.612 [0.536, 0.700] |

The chain's constant moves these scores by 0.009 to 0.038, inside the intervals, and never upward: the recorder is
not what holds the avatars' bid scores below the people's 0.73. The other three questions change by 0.043 or less
on 14 to 137 events.

**Self-test of the changed recorder** (path: the production page, driver, WebSocket protocol and converter in
headless Chrome; the vendor's session and JavaScript SDK replaced by a stub whose "room" is the flash-and-click
loopback of section 3; `scripts/avatar_recorder_selftest.py`, records under `runs/av_offset/selftest/`).

| Check | No added delay | Video held 300 ms |
|---|---|---|
| Run errors, count | 0 | 0 |
| `agent.webm` kept; frames in WebM and MP4, count | yes; 927 and 927 | yes; 929 and 929 |
| Conversion shift, largest over all frames, ms | 0.0 | 0.0 |
| Flash minus click in WebM and in MP4, ms (31 events) | −99 and −99 | −278 and −278 |
| Self-report: frames with a sender capture time, % | 100 | 100 |
| Self-report: video delay (presentation minus capture), ms | 37 | 336 |
| Warning from `av_timing.flags` | capture-time stamping, about 37 ms | capture-time stamping, about 336 ms |

The self-test found one fault before it could reach a paid run: `-fps_mode vfr` alone still rounded a 30 frames
per second WebM onto a 1/30 s grid (up to 20 ms, flash minus click −70 ms in the MP4 against −99 ms in the
WebM); `-enc_time_base 1:1000` removes it. The vendors' 25 frames per second recordings were not affected.

Not established: the audio jitter-buffer delay in the self-report read 229 to 350 ms on these localhost runs,
more than the audio delay the recording implies (about 55 ms). On the HeyGen sessions the same statistic agreed
with the measured lead (89 ms against 100 ms). The changed recorder has not yet run against a real vendor.
