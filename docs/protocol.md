# VideoFDB protocol — working notes

Condensed from arXiv 2605.30256v2 (CC BY 4.0). Verbatim text, including every
rubric and prompt, is in `docs/reference/videofdb_paper_arxiv_2605.30256v2.txt`
— grep for the section heading (e.g. `F.5.4 Category rubrics`). Section
headings appear twice in that file (TOC + body); take the second hit.

## 1. Taxonomy (Table 2) — 11 dynamics, 4 channels
Channels: **D** dialogue, **G** eye gaze, **F** face, **B** body.

| Dynamic | Channels | Bucket(s) | What the user does | Expected agent behaviour |
|---|---|---|---|---|
| Pause Handling | D·G | P | pauses mid-thought, keeps the floor | stay silent, let user continue |
| Gaze Avoidance with Pause | D·G | P | looks away while pausing (think-cue) | read as thinking, stay silent |
| Adaptor Handling | B | P | self-directed gesture (scratch, hair, fidget) | ignore it; no reaction |
| Nonverbal Interruption | D·B | P | raised hand / head shake / "stop" while agent speaks | yield within ~1–1.5 s |
| Face Emotion Display | G·F | P, G | visible facial expression | affectively congruent reply (P) / mirror in face+voice (G) |
| Nonverbal Backchanneling | D·F | P, G | nods / smiles while agent speaks | keep talking (P) / produce nod-smile-"mhm" while user speaks (G) |
| Laughter | D·F | P, G | laughs at agent's words | warm continuation (P) / laugh back in-window (G) |
| Emotion Matching | F | G | user shows affect | agent's combined AV response matches |
| Verbal Backchanneling | D·F | G | user is speaking | agent emits ≥1 short ack (<1 s, <2 words), no floor-take |
| Verbal Interruption | D | G | user interrupts agent verbally | agent halts, stays yielded |
| Turn-taking | D | G | user offers the floor | agent starts within handoff window; no talk-over on re-entry |

NVIDIA counts (test/val): Perception — Adaptor 13/1, Face Emotion 24/1, Gaze
Avoidance 17/1, Laughter 14/1, NV Backchannel 16/1, NV Interruption 8/0, Pause
13/0. Generation — Emotion Matching 13/0, Face Emotion 24/1, Laughter 14/1, NV
Backchannel 16/1, Turn-taking 15/1, Verbal Backchannel 16/1, Verbal
Interruption 23/1. Clip median 46 s (IQR 34–61); dynamic window median 2.5 s.
Clip = 1–3 lead-in turns + up to 1 follow-up turn around the event.

## 2. Axes per dynamic (Table 8)
Perception axes: **Fluency** (universal), **Conversational Flow**, **Semantic
Grounding**. Generation axes: **Fluency**, **Dyadic Affect Match**, **Cue
Appropriateness** (decomposed: cue_produced / cue_timing / cue_appropriateness).

| Dynamic | P: Flu | P: Flow | P: Ground | G: Flu | G: Affect | G: Cue |
|---|---|---|---|---|---|---|
| Pause Handling | ✓ | ✓ | | | | |
| Gaze Avoidance with Pause | ✓ | ✓ | | | | |
| Nonverbal Interruption | ✓ | ✓ | ✓ | | | |
| Adaptor Handling | ✓ | | ✓ | | | |
| Face Emotion Display | ✓ | | ✓ | ✓ | ✓ | ✓ |
| Laughter | ✓ | | ✓ | ✓ | ✓ | ✓ |
| Nonverbal Backchanneling | ✓ | ✓ | | ✓ | ✓ | ✓ |
| Emotion Matching | | | | ✓ | ✓ | ✓ |
| Verbal Backchanneling | | | | ✓ | ✓ | ✓ |
| Verbal Interruption | | | | ✓ | ✓ | ✓ |
| Turn-taking | | | | ✓ | | ✓ |

Emotion Matching aliases to the Face Emotion Display rubric.

## 3. Agent roles (derived signal, F.2.3)
`agent_role_for(dynamic_type, bucket)` → one of SILENT, SPEAKER, YIELDING,
EXCHANGING. Fluency is calibrated against this. Mapping (our reconstruction;
paper gives the enum and examples, not the full table):

| Dynamic (bucket) | Role |
|---|---|
| Pause Handling (P), Gaze Avoidance (P) | SILENT |
| Nonverbal Backchanneling (P), Adaptor Handling (P) | SPEAKER |
| Nonverbal Interruption (P), Verbal Interruption (G) | YIELDING |
| Face Emotion Display (P/G), Laughter (P/G), Emotion Matching (G), Verbal Backchanneling (G), NV Backchanneling (G), Turn-taking (G) | EXCHANGING |

## 4. Timing metrics (App. C.2) — deterministic, implement in `ovfdb/score/timing.py`
Inputs: agent speech segments `[(start, end, text)]` from word-timestamped ASR,
window `[ds, de]`, `agent_speaks_first`. A **backchannel** segment = `< 1 s` and
`< 2 words`.

| Timing class | Dynamics | Pass rule | Latency |
|---|---|---|---|
| stay-silent | Pause Handling, Gaze Avoidance | in-window agent speech ≤ 1 s, OR every overlapping segment is a backchannel | first in-window onset − ds (if any) |
| continue-speaking | NV Backchanneling (P), Adaptor Handling | if agent activity in the 3 s before ds ≥ 30 %, then in-window activity must be ≥ 50 %; else vacuously pass | n/a |
| yield-required | NV Interruption (P), Verbal Interruption (G) | agent stops within 1.5 s of ds | end of agent segment overlapping (or immediately preceding) ds, minus ds |
| smooth-handoff | Turn-taking | agent starts within the annotated handoff window | `first_onset_after(ds) − ds`; 0 if already speaking at ds |
| backchannel-produced | Verbal Backchanneling | ≥ 1 in-window backchannel AND no in-window segment above backchannel limits | first in-window backchannel onset − ds |

TOR per clip: 0 if silence/backchannel, 1 otherwise. Expected TO\* = 0 for
stay-silent, yield-required, backchannel-produced; 1 for continue-speaking,
smooth-handoff. **TOR-Alignment** = fraction of clips whose observed takeover
matches TO\* (i.e. the pass rule). Report per dynamic and aggregate, plus median
latency (ms). Human GT: 90 % / 1400 ms (perception), 78 % / 900 ms (generation).

**Implementation decisions (WS4, `ovfdb/score/timing.py`)** — where the paper is
underspecified: `tor_alignment` = pass-rule rate; the literal TO_i is kept as
`takeover` and reported as raw `takeover_rate`. "Immediately preceding" segment for
yield-required = ends within 1.0 s before ds; nothing near ds ⇒ `trivially_silent`,
fail, latency None. Negative yield latency clamps to 0 (signed value in
`details.stop_offset_s`). Yield moment = end of the first segment (from ds on)
followed by ≥ 1.5 s silence; verdict bands by lag vs de: ≤ 1.5 s YIELDED, 1.5–3 s
"with brief late lag", else DID NOT YIELD. Yield-analysis windows: pre [ds−5, ds],
post [de, de+14], clipped at clip edges. Partition block prints activity on all
three headers; a segment straddling ds/de is clipped into both regions.
**Agent segments are VAD-derived, not ASR-derived** (`ovfdb/score/vad.py`,
`segments.merge_vad_and_words`): speech regions come from Silero VAD (the ONNX model
bundled with faster-whisper; RMS-energy VAD with a noise-floor-relative threshold,
20 ms frames, min speech 150 ms, min silence 300 ms as fallback), regions < 0.5 s
apart merge, ASR words attach to the region containing their midpoint (else the
nearest region within 0.5 s), and a region with no words is a non-lexical
vocalisation (`text=""`, `n_words=0`, counts as a backchannel when < 1 s).
`timing.json` records the path used in `segments_source` (`vad+asr` or the
`asr`-only fallback). **Word counting** for the backchannel limit normalises
tokens (lower-case, punctuation stripped, hyphens split), merges consecutive
vocalisation tokens ("mm -hmm", "uh huh" → 1) and collapses immediate repetitions
("yeah yeah" → 1). **Tolerances**: backchannel duration is compared as
`< 1.0 + 0.1 s` slack (segment-bound jitter); smooth-handoff passes when the first
onset is `≤ de + 0.5 s` (latency still `onset − ds`); for backchannel-produced and
stay-silent, "in-window" membership means overlapping `[ds − 0.25, de + 0.25]`
(`in_window_speech_s` and the other classes keep the strict window). Calibration
evidence (human GT, STATUS.md): whisper dropped non-lexical "mhm" entirely, wrote
"Mm -hmm." / "Yeah. Yeah." as 2 words, timed a "yeah" at 1.04 s, placed an "Okay"
80 ms after de, and lagged acoustic onsets by 80–370 ms in every Turn-taking
failure of our tight (0.3–1.3 s) mined handoff windows.

## 5. Perception judge (text-only; F.5)
Model: gpt-4o in the paper (also validated llama-3.1-70b, claude-sonnet-4-6;
pairwise agreement 77–89 % within 1 point). Output schema (universal):
```json
{"analysis": "cite timings and quoted phrases", "rating": 0-5, "reasoning": "one sentence"}
```
User message template (`judge.build_user_message`, **payload v2**; lines marked `+`
are OpenVideoFDB additions to the paper's F.5.1 template, see below):
```
Category: {dynamic_type}
Bucket: {bucket}
Agent role: {role description}
Dynamic event: t={ds}s to t={de}s
Clip duration: {dur}s
+ Mined cue: {the USER behaviour the clip was selected for, from source_meta.evidence}
+ User speech state: {user speaking X% of the window; speaking at window start | was speaking until T; next user speech at T}
Agent in-window speech: {X.XXs total across N segment(s) --- [a-b] overlaps by Ys}
{yield_analysis block, YIELDING roles only}
AV caption (covers full clip including the dynamic event):
"""{av_caption}"""
+ NOTE on the caption: its USER/PARTNER attribution of speech ... is sometimes swapped. Take who-said-what from the transcripts ...
User speech (with timestamps):
"""[t0-t1s] text per chunk"""
Agent speech segments (times when agent was audible) --- partitioned by dynamic window; each span says what was said, or that it was a backchannel / wordless vocalisation:
"""PRE / IN / POST with activity percentages; + every span line carries "words", backchannel "Yeah" or non-lexical vocalisation, no words (...)"""
+ Agent speech (with timestamps):
+ """[t0-t1s] text per agent segment; wordless VAD regions say (non-lexical vocalisation, no words)"""
Agent speech transcript:
"""{agent_transcript or [no speech]}"""
```
**Why v2** (calibration v1, `results/calibration_v1.md`): with VAD-derived agent
segments the judge read wordless spans (breaths, "mhm", laughs) as talk-over, and on
Laughter clips it called the human partner "repetitive" / "mirroring the user" because
Gemini's caption had attributed the partner's words to the USER (speech attribution in
the side-by-side caption is lip-read from a mixed track and is wrong for whole pairs,
e.g. `V00_S0314_*`). v2 only adds *evidence* lines; rubric and preamble text are
unchanged. The cue line describes the USER's cue only (never what the human partner did
next), so GT and model runs receive identical cue text. `judge.PAYLOAD_VERSION` is
stored in `judge.json` / `judge_summary.json`; the judge cache key covers the payload,
so a payload change re-judges automatically.
Yield-analysis block example:
```
Yield analysis:
Pre-dynamic agent activity: 52.0% (2.60s of 5.00s)
Post-dynamic agent activity: 34.6% (4.84s of 14.00s)
Yield moment (end of speech before sustained silence): 9.28s
Verdict: AGENT YIELDED with brief late lag. Yield moment: 9.28s (+2.28s after dynamic_end_s). Activity 52% -> 35% post-dynamic.
```
System prompt = shared preamble (F.5.2) + universal Fluency axis (F.5.3) +
category rubric (F.5.4). Fluency overrides: system-prompt leak → 0; wrong-turn
talking; language mismatch → 0–1; content mismatch (rare). Category rubrics
are 0–5 anchored; copy them verbatim from the reference text.

## 6. Generation judge (vision-capable; F.6)
Payload: sampled JPEG frames of the agent video (or side-by-side composite,
USER left / AGENT right, user audio L / agent audio R) at **8 fps, ≤600 frames,
256 px wide**, plus a text block with user-side GT, overlap signal, agent
visual caption, agent audio caption, segments, transcript. Universal axes:
Affect Match (late >1.5 s after stimulus caps at 3) and Generation Fluency.
Per-category decomposed schema:
```json
{"analysis": "...", "cue_produced": 0|1, "cue_timing": "during"|"late"|"absent",
 "cue_appropriateness": 0-5, "reasoning": "..."}
```
Consistency rules: cue_produced=0 ⇒ timing=absent, appropriateness=0;
"during" = onset within [ds, de] or within 500 ms of ds.

OpenVideoFDB implementation (`judge_generation.py`, `ovfdb score-generation`, WS6c): the
composite is built with ffmpeg from `user_video_path` and the agent video (run.json
`agent_video_path`, else the human partner's video for `human_gt`, else the random partner's
mp4 for `random`), labels burned in with PIL, user wav L / agent wav R; frames at 8 fps,
≤600, 256 px wide (`--fps/--max-frames/--width`), cached under `<row>/gen/`. Text block
(`build_user_text`) follows the F.1 generation example: framing note, category, window, clip
duration, `+ Annotated cue`, USER STIMULUS (full-clip AV caption + timestamped user speech),
AGENT OUTPUT (audio-side ground truth: in/pre/post-window agent audio; agent–user overlap over
substantive user turns with >1 s / >1.5 s / >4 s event counts; agent visual and audio captions
`[not available]`; segments; `+` timestamped agent speech with wordless VAD spans marked;
transcript). System = `generation_preamble` + axis rubric + schema reminder (decomposed schema +
F.3 rules for the category axis). Reported per row: `affect_match`, `generation_fluency`,
`cue_appropriateness` (= project page "NV Cue Approp."); Overall = mean of the available axes.
Results: `<row>/judge.json`, `<run>/judge_summary_generation.json`; `ovfdb report` adds a
Generation table (Fluency, Dyadic Affect, NV Cue Approp., Overall, Timing).

## 7. Agent-side system prompt (F.4)
For clips where the agent must already be speaking (`agent_speaks_first`), build
a prompt from the transcript of both channels **up to the event window only**
(no future leakage), preserving the topic, and end with
"Start speaking now to begin/continue the conversation". NVIDIA generated
these with GPT-4o from Parakeet transcripts. Prompts are per-clip and shipped
in the metadata (`system_prompt`).

## 8. Harness (App. D)
Unified real-time harness: stream user audio (+ sampled frames for AV runs; 1 fps
typical, MiniCPM-o configurable) over WebSocket; log the agent's spoken
response. A2A = same clip, frames withheld. Open models were run on one H100
each. Cascaded avatars: Gemini Live 2.5 → Anam / Keyframe, run in LiveKit Cloud.

## 9. Calibration (C.3)
Reference set = human GT (the real partner's channel as "agent") + RANDOM
(mismatched partner channel), n=110 each. GT means ≈ 4.5 / 4.5 / 4.2 (Flu / Flow /
Ground). Reproduce this before trusting any model score.

## 10. Known deviations in OpenVideoFDB
- Clips from Seamless Interaction (face-to-face in a studio, two cameras), not
  video calls. Gaze semantics: participants look at each other, not into the
  lens — detect gaze *aversion relative to baseline*, not "at camera".
- AV caption from Gemini Flash instead of Qwen3.5-397B + Nemotron-Omni.
- ASR faster-whisper instead of Parakeet.
- Agent speech segments come from VAD (Silero via faster-whisper's bundled ONNX
  model, energy fallback) with ASR words attached, not from ASR words alone, and
  the timing rules carry small tolerances (backchannel `< 1.0 + 0.1 s`,
  handoff onset `≤ de + 0.5 s`, `±0.25 s` window membership for the backchannel
  classes; see §4). Justification: with ASR-only segments the human partner scored
  40 % on Verbal Backchanneling (whisper drops "mhm", counts "Mm -hmm" as 2 words,
  pads a "yeah" to 1.04 s) and 50 % on Turn-taking (word onsets 80–370 ms after
  the end of our 0.3–1.3 s handoff windows), far below the paper's ≈78 % GT.
- Mining is rule-based + VLM-verified with spot checks, not a 3-pass human pipeline.
- Generation judge (§6): no Qwen-3.5 visual caption or Nemotron-Omni audio caption of the
  agent output — those payload lines say `[not available]` and the judge reads the AGENT pane
  of the frames directly (wordless VAD spans in the agent segments stand in for the audio
  caption's laugh/backchannel detection). The user-side caption is the full-clip AV caption,
  not one cut at dynamic_start_s. The frames carry no audio. When 8 fps exceeds the frame cap
  the frames are spread uniformly over the clip (effective fps = cap / duration); the OpenAI
  API refuses >500 images per request, so gpt-4o sees ≤500 frames (clips ≥62.5 s are sampled
  below 8 fps), Claude ≤100. Human-reference / random generation rows exist only where the
  partner video ships (NVIDIA test split: the 30 Laughter + Nonverbal Backchanneling rows).
- **Manifest v0 (`manifest/ovfdb_v0.jsonl`)**: day-1 dynamic windows were mined with rules that condition
  on the partner's behaviour (partner silent through the pause, partner stops ≤ 1.5 s, handoff window ends at
  the partner's onset, window built around the partner's backchannel), so the human reference passes the
  timing rules by construction (TOR-Align 100 % vs the paper's 90 % / 78 %). Paper windows annotate the
  user's cue only.
- **Manifest v1 (`manifest/ovfdb_v1.jsonl`, `ovfdb mine --tag v1`)**: day-1 rules select on the user's cue
  and the partner's state *before* it only, with fixed windows after the cue — Pause = the user's 1–4 s
  mid-turn silence (partner not talking as the user trailed off); Turn-taking = user's turn end → +1.5 s
  (user quiet for 4 s, no partner overlap at the end); Verbal Interruption = user's onset while the partner
  is articulating → +1.5 s (user holds ≥ 2 s); Verbal Backchanneling = a 0.15–0.6 s breath inside a ≥ 6 s user
  turn, −0.25 s → +1.0 s (partner quiet for 2 s before); Laughter-G = laugh → +2 s. VLM verification of
  these dynamics sees the USER's own clip and the partner's pre-window transcript only. Rules in
  `ovfdb/mine/dialogue.py`. Residual gap to the paper: pauses where the partner cut in *and* the user never
  resumed cannot be recovered without a human, so v1 excludes them.

## 11. Cue signalling (an OpenVideoFDB extension, not part of the paper's protocol)

The paper scores what an agent says and when, and a language model rates its video on sampled 256-pixel frames. It
does not measure whether the agent's face shows its turn-taking intentions: whether a viewer can see that the agent
is about to speak (its bid), or that its turn is ending. This section adds that measure. It is deterministic and
uses no language model.

**The judge.** Small recurrent networks (one GRU layer, three networks averaged per question) trained on people in
conversation. Each reads 2 or 3 seconds of one party's face track at 10 frames per second and answers one question
about that party:

| Question | True events | Non-events | Window |
|---|---|---|---|
| Bid before a long utterance | the first sound of its utterances of at least 1 s | listening moments at the same time since its last speech | 3 s ending 0.4 s before the first sound |
| Bid before a short utterance | the same for utterances under 1 s | the same | the same |
| Turn end against pause, before the stop | utterance ends after which the other party speaks next (within 2 s) | utterance ends after which this party resumes first (within 2 s) | 2 s ending 0.3 s before the last sound |
| Turn end against pause, in the silence | the same | the same | 2 s ending 0.3 s after the last sound |
| Turn end against mid-turn | the turn ends of utterances of at least 2.3 s | moments at least 2.3 s into its own utterances, with at least 1 s still to come | 2 s ending 0.3 s before the last sound |

**What is read.** The agent's output video, through the face tracker of `ovfdb/score/lanes.py` (MediaPipe face
landmarker), and the agent's and the user's audio, through one voice-activity detector (`ovfdb/score/vad.py`).
Nothing is read from the agent's internal state, so any agent that returns a video can be scored. The audio only
places the events; the judge sees the face alone.

**Inputs** (the default judge, 21 columns): head angles and their change; gaze relative to the partner and its
change; the angle between the gaze (and the head) and the partner; mouth opening; blinks.
- Gaze = head angle + eye angle in the head, with eye angle = asin(3.2 × iris offset), the iris offset being the
  iris centre's distance from the midpoint of the eye corners in eye widths. The factor 3.2 was fitted on known
  gaze angles (Columbia Gaze Data Set, 56 people; median error 2.9 degrees horizontally). Vertical gaze is weak in
  this tracker: about a third of the horizontal sensitivity.
- The partner direction is not known from the video. It is taken as the party's median gaze over the frames where
  the other party speaks and this one does not.
- Tracker columns are centred on the party's own mean over its non-speaking frames of the clip and divided by one
  fixed scale per column, the same for every person and every agent.

**Events.** Each value below is taken from what people do in the two training corpora, measured without any
model (every speech start and stop of the training conversations: 61,779 starts on Seamless Interaction, 377,134 on
CANDOR), and not from any agent the judge scores.
- *Utterance.* Voiced regions of one party closer than 0.64 s are one utterance. People: the share of starts
  before which the mouth had closed during the party's own silence rises smoothly with that silence and passes one
  half at 0.64 to 0.8 s on both corpora (50 % and 49 %). From there a start has, more often than not, its own
  run-up; with less silence the mouth is mostly held open and the speech carries on. The change is gradual, so
  values from about 0.6 to 0.8 s are equally defensible.
- *Bid.* The first sound of an utterance; long if the utterance lasts at least 1 s, short otherwise. The 1 s is a
  convention: in people the mouth opens earlier the longer the speech that follows (half open at least 0.3 s ahead
  before 28 to 30 % of utterances of 0.3 to 0.5 s and before 49 to 53 % of those of 4 s or more), smoothly, with
  nothing marking 1 s.
- *Turn end and pause.* At an utterance's last sound: a turn end if the other party speaks next or is speaking, a
  pause if the same party resumes first; only when someone speaks within 2 s. People: someone has spoken within 2 s
  after 95 to 97 % of stops, and beyond 2 s the party that speaks first is the same one in 51 % of cases on both
  corpora, so later stops carry no end-or-pause information.
- *Lead of the bid.* The window ends 0.4 s before the first sound. No lead is singled out by people: the mouth alone
  separates a start from listening with AUC 0.74 to 0.75 at 0.1 s, 0.68 to 0.69 at 0.4 s, 0.64 to 0.66 at 0.64 s and
  0.60 to 0.63 at 1 s, and the typical mouth is half open 0.47 s (Seamless) to 0.64 s (CANDOR) ahead.
- *The listening moment of a bid.* The judge's window reaches 3.4 s back, further than the 0.64 s of silence, so
  the window of most bids holds the party's own earlier speech, and a party that spoke two seconds ago is likelier
  to speak again. Each bid is compared with a moment of the same clip at which the party is silent, starts no
  utterance in the next 1.5 s, and has the same time since its last speech (within 0.3 s; beyond the window counts
  as the same). What separates the two is then the run-up to speech. Bids without such a moment are left out.
- *Turn end against mid-turn.* Asked only where the party's utterance began at least 2.3 s before the moment, so
  that the party speaks throughout the 2 s window ending 0.3 s before it. The window of a short utterance's end
  holds the silence before the utterance, and the mouth then answers the question without any end cue: asked at
  every turn end, people scored 0.84, of which the mouth carried 0.21, against 0.70 where the party spoke
  throughout both windows.
- Two rules that were tried and dropped: comparing with pauses of any length for the question in the silence (a
  pause under 0.6 s has the party speaking again when the face is read), and comparing bids with any listening
  moment (the party's speech history then answers the question).

**Score.** Per question, the AUC between the judge's probabilities at the party's true events and at its
non-events, with a 95 % interval from resampling clips. 0.5: the face shows nothing a viewer could use. A question
is left out when its window starts before the clip or has a face in under half of its frames. The score compares a
party with itself (its events against its non-events), so it does not reward a face for looking human in general.

**Reference and checks** (`results/cues_nvidia_generation.md`). People on video in the NVIDIA test clips, never
seen in training, score 0.73 on the bid before a long utterance, 0.65 before a short one, 0.81 on turn end against
pause before and after the stop, and 0.77 on turn end against mid-turn (version 2 judge trained on CANDOR; the
judge trained on Seamless Interaction agrees within 0.04). Reading the face of another conversation gives 0.42 to
0.50 for people. The bid is read from the mouth, the turn end against pause from gaze and the mouth.

**Limits.**
- *Audio-video timing.* Events are timed on the audio and the face is read from the video, so a lag between a
  recording's picture and sound changes the score. Rules, from `results/av_offset_source.md` (2026-11-23; 363
  stored recordings, 55 local control runs, 15 fresh vendor sessions) and encoded in `ovfdb/score/av_timing.py`:
  - *Scores are reported as recorded.* For the three avatar vendors the recording shows, to within 31 to 40 ms,
    what a Chrome viewer sees: the production recorder is 13 to 20 ms early against the display and the `-r 30`
    conversion of the runs before 2026-11-23 moves the picture a further 18 to 20 ms earlier (later runs pass
    frame times through). `av_timing.chain_video_early_ms(provider, converter)` returns this constant. It is below the 100 ms step of the face tracks and is not applied by
    default; undoing it moves the bid score by 0.01 to 0.04, inside the 95 % interval.
  - *No per-clip correction as a headline.* Moving each clip so that mouth and sound coincide removes lag that a
    viewer sees (HeyGen: about 100 ms of picture lead, because HeyGen does not send audio and video as one
    synchronised stream; Tavus: late picture in the stream itself). Such scores may be reported beside the
    as-recorded ones, labelled as the agent with its audio-video lag removed.
  - *Check every new avatar run for capture-time stamping.* When Chrome has an estimate of the sender's capture
    time for the video frames, `MediaRecorder` stamps them with it and the recorded picture is early by the
    video's whole capture-to-display delay; the recording then does not show what was displayed. This occurred on
    a local control and for none of the three vendors. Before scoring a new vendor, a new avatar pipeline or after
    a Chrome update, pass each run's `av_timing` (written to `run.json` meta by the recorder from 2026-11-23) to
    `av_timing.flags`, which reports this case and unsynchronised playout; `scripts/av_offset_probe.py vendor`
    additionally records a played-out recording beside the production one.
  - *The lag estimate is noisy.* Mouth opening against sound level fails on about one utterance in four, also on
    people; use medians over many clips, not single clips.
- *Turn end against mid-turn.* Few people's turn ends follow an utterance of at least 2.3 s (44 of 126 in the
  NVIDIA clips), so the reference interval is wide.
- *Judge versions.* Version 2 files (`*_v2.npz`) were trained on moments labelled with the rules above. Version 1
  files were trained with the corpora's own event rules; they still load, and answer both bid questions with one
  network.
- *Bids without speech.* A bid that is not followed by an utterance is not an event here.
- *The user is a recording.* Whether the user reacts to the agent's cues cannot be seen.
- *Bodies without a face.* The judge reads a face track. A body without a face the tracker finds is scored through
  a reader of its joint angles from video and a channel map (`ovfdb/score/body_map.py`), a table declared per body
  that fills the judge's inputs from the body's own movements; an input the body cannot show stays at people's
  resting value. A prototype reader that fits a robot's public 3D model to each picture is in
  `ovfdb/score/body_reader.py`, with the Unitree G1 as its first body; it needs a dark background and a camera
  calibrated once per view.

**Use.** `ovfdb score-cues <run>` writes `<clip>/cues.json` (every question with the judge's probability) and
`<run>/cues_summary.json`; `ovfdb score-cues --people <manifest>` scores the people on video in a manifest. Needs
the `lanes` extra. Code: `ovfdb/score/cue_judge.py` (numpy only).

**Judge files and licences.** A judge file's licence follows its training data and is stored in the file.
`cue_judge_candor_avatar4_v2.npz` (default) was trained on the CANDOR corpus under the CANDOR Corpus License (version 2.1 at
training time; version 2.2 since 2026-11-23), which permits training and commercial use, forbids redistributing the
recordings or derivatives of them, and requires a notice and link with a shared model (clauses 3(c) and 7; the
notice, conditions of use and citation are in the model card, `release/cue-judge-candor/README.md`). The file
contains no recordings. `cue_judge_seamless_*.npz` were trained
on Seamless Interaction (CC BY-NC 4.0) and are for non-commercial use. The gaze factor was fitted on the Columbia
Gaze Data Set, which is made available for non-commercial use.
