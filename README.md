# OpenVideoFDB

An open, runnable implementation of **VideoFDB**, NVIDIA's benchmark for full-duplex
audio-visual conversational agents
([paper](https://arxiv.org/abs/2605.30256) ·
[dataset](https://huggingface.co/datasets/nvidia/video-full-duplex-benchmark) ·
[project page](https://research.nvidia.com/labs/amri/projects/video-fdb/)).

VideoFDB asks a simple question of a video-call agent: while the user is still talking,
pausing, nodding or laughing, does the agent do what a good human listener would do, and
at the right moment? NVIDIA published the dataset (gated) and the protocol, but no
evaluation code or official scorer. This repository provides:

- **The full evaluation pipeline**: a real-time harness that streams a clip's user audio
  (+ 1 fps frames) into an agent and records its speech; the paper's deterministic timing
  metrics (TOR-Alignment, latency, App. C.2); and its LLM-as-judge rubrics (App. F),
  ported verbatim, with a calibrated evidence payload.
- **Agents out of the box**: Gemini Live, OpenAI Realtime (audio-visual and audio-only),
  a human-reference player (the real partner's channel) and a random-partner baseline.
- **An adapter for NVIDIA's dataset** so the same pipeline scores the real benchmark if you
  have access, and **an open clip set** mined from Meta's
  [Seamless Interaction](https://huggingface.co/datasets/facebook/seamless-interaction)
  corpus (CC BY-NC 4.0) for anyone who does not.
- **A human annotator page** (`ovfdb review`) to check mined clips by eye.
- **Cue signalling**, an extension that is not part of the paper: a judge trained on recorded
  conversations scores, from an agent's output video, whether its face or body shows that it is about to
  speak and that its turn is ending. See *Cue signalling* below.
- **An adapter for robots and other bodies without a face**: a reader of the robot's joint angles
  from video (a fit of its public 3D model to each picture) and a per-body table that fills the cue
  judge's inputs from the body's own movements (a torso turn for gaze, a forward bend for the
  mouth), both with the Unitree G1 as the first body. See *Robots and other bodies without a face*.

Status (2026-10-16): the pipeline reproduces the paper's human-reference numbers on the
NVIDIA test split where that is computable, and the two API models land within 0.25
overall of the project page on the full 226-row test split (both AV2A and A2A). The
generation (video-out) judge is implemented and run on the human reference and on three
cascaded avatar pipelines (Tavus CVI, Anam, HeyGen LiveAvatar). See *Results* and *Status* below.

## Results

Notation follows the project page: `AV2A` = frames + audio in, audio out; `A2A` = same
agents with video withheld; `AV2AV` = a real person (video out). `Timing` =
TOR-Alignment % / median latency. Judge: gpt-4o. All tables and notes live in `results/`.

**NVIDIA test split, human reference** (`results/nvidia_human_reference.md`): the partner
channel ships for 30 of the 172 test clips (Laughter and Nonverbal Backchanneling, both
buckets), so the human reference is computable on those 60 rows.

| | Fluency | Conv. Flow | Vis. Ground. | Overall | Timing |
|---|---|---|---|---|---|
| OpenVideoFDB, human reference (60 rows) | 4.57 | 4.06 | 3.64 | 4.22 | 100 % |
| Paper, human reference (all 226 rows) | 4.16 | 4.20 | 4.24 | 4.20 | 90 % / 1400 ms |
| Per category: Laughter (P) ours / paper | | | | 3.86 / 3.86 | |
| Per category: Nonverbal Backchanneling (P) ours / paper | | | | 4.53 / 4.12 | |

**NVIDIA test split, all 226 rows** (`results/nvidia_test.md`; per-dynamic tables and
bootstrap CIs there). Same clips, windows, captions and ASR as the paper; judge gpt-4o.

| Model | Setting | Fluency | Conv. Flow | Vis. Ground. | Overall | Timing | Paper overall / timing |
|---|---|---|---|---|---|---|---|
| Human reference (60 rows) | AV2AV | 4.57 | 4.06 | 3.64 | 4.22 | 100 % / — | 4.20 / 90 % / 1400 ms |
| Random baseline (mismatched partner) | AV2AV | 1.57 | 2.06 | 2.73 | 2.03 | 53 % / 0 ms | — |
| Gemini 3.1 Flash Live | AV2A | 2.72 | 3.28 | 3.22 | 3.00 | 57 % / 1192 ms | 2.84 / 66 % / 1720 ms |
| OpenAI gpt-realtime | AV2A | 2.73 | 2.94 | 3.37 | 3.00 | 56 % / 1412 ms | 2.75 / 72 % / 5400 ms |
| Gemini 3.1 Flash Live | A2A | 2.93 | 3.41 | 3.22 | 3.13 | 59 % / 1172 ms | 3.03 / 69 % / 1240 ms |
| OpenAI gpt-realtime | A2A | 2.66 | 2.94 | 3.15 | 2.88 | 60 % / 1108 ms | 2.97 / 67 % / 4440 ms |

The paper's visual-stream-ignorance finding reproduces: AV2A and A2A differ by about 0.1
overall per model with overlapping CIs. Our Conv. Flow runs higher and Gemini's Fluency
lower than the paper's; TOR-Alignment is 56–60 % against 66–72 %; our gpt-realtime
latency is 1.1–1.4 s where the paper reports 4.4–5.4 s (onset definition, see the notes).
The validation-split smoke test (11 public rows) is in `results/nvidia_validation.md`.

**NVIDIA test split, generation bucket (video out), 121 rows** (`results/nvidia_test.md`, Generation section):
vision judge on side-by-side frames, rubrics from the paper's F.6. Fluency / Dyadic Affect /
NV Cue Approp. / Overall. The human reference exists for the 30 rows with a partner video.

| Model | Setting | n | Fluency | Dyadic Affect | NV Cue | Overall | Timing | Paper overall / timing |
|---|---|---|---|---|---|---|---|---|
| Human reference | AV2AV | 30 | 4.17 | 3.30 | 3.00 | 3.49 | — | 3.92 / 78 % / 900 ms |
| Random baseline | AV2AV | 121 | 2.17 | 1.77 | 0.97 | 1.63 | 31 % / 0 ms | — |
| Tavus CVI, cascaded (Phoenix-4.5 + tavus-gemma-4) | AV2AV | 121 | 3.79 | 2.30 | 1.65 | 2.63 | 31 % / 1956 ms | (Griffin Lite, full-duplex: 3.83 / 63 % / 1892 ms) |
| Anam, cascaded (Cara-4 + Gemini 3 Flash) | A2AV | 121 | 3.41 | 1.51 | 1.26 | 2.15 | 44 % / 2092 ms | Gemini 2.5 + Anam: 2.80 / 44 % / 2840 ms |
| HeyGen LiveAvatar, cascaded (Helen + gpt-5.4-nano) | A2AV | 121 | 4.16 | 2.33 | 1.52 | 2.74 | 39 % / 1800 ms | — |

All three avatars are the vendors' hosted cascaded pipelines (STT → LLM → TTS → lip-synced
renderer); Tavus CVI additionally sees the user's camera. None of them laughs, nods or smiles
inside a window as a behaviour (NV Cue 0.00 on all 30 Laughter and Nonverbal Backchanneling
rows for Tavus and Anam; one smiling row on each dynamic for HeyGen), which reproduces the
paper's finding that cascaded avatars cannot insert nonverbal cues during the user's turn.
HeyGen and Tavus CVI are not separable overall (paired difference +0.12, 95 % CI −0.12 to +0.35);
HeyGen is more fluent (+0.37, CI +0.11 to +0.64) and both are above Anam. CIs cover row sampling
only (one judge, one run per vendor); see the generation notes in `results/nvidia_test.md`.

![Turn-taking latency: the user finishes a sentence; the human partner answers after 0.5 s, Tavus CVI after 2.2 s, HeyGen after 2.3 s, Anam after 3.7 s](docs/media/avatars_turn_taking_c02_v2.png)

*Turn-taking latency on one open (Seamless-derived) clip: the user finishes a sentence and the
human partner answers in 0.5 s; the three cascaded avatars take 2.2–3.7 s. Frame from
`scripts/avatar_sbs.py` (user | human partner + avatars | event timeline, each pane with its own
speech strip). The NVIDIA clips cannot be shown, so the avatars were re-run on 7 Seamless clips
for this figure (`runs_v1/post`); the pattern matches the NVIDIA Turn-taking medians (HeyGen /
Tavus 1.9 s, Anam 5.1 s). Clip: Seamless Interaction Dataset (Meta FAIR), CC BY-NC 4.0.* Fluency, cue and timing match the paper's cascaded rows; Dyadic
Affect runs lower for every configuration including the human reference (judge-side offset,
see the notes).

**Open Seamless-derived set, 60 day-1 rows** (`results/v0_summary.md`, manifest v0):

| Model | Setting | Fluency | Conv. Flow | Vis. Ground. | Overall | Timing |
|---|---|---|---|---|---|---|
| Human reference | AV2AV | 4.25 | 4.60 | 3.40 | 4.12 | 100 % / 508 ms |
| Random baseline | AV2AV | 2.55 | 3.40 | 2.30 | 2.70 | 35 % / 40 ms |
| Gemini 3.1 Flash Live | AV2A | 3.25 | 4.40 | 2.90 | 3.45 | 60 % / 704 ms |
| OpenAI gpt-realtime | AV2A | 3.05 | 4.50 | 3.40 | 3.50 | 50 % / 904 ms |
| Gemini 3.1 Flash Live | A2A | 3.55 | 4.40 | 3.20 | 3.67 | 58 % / 694 ms |
| OpenAI gpt-realtime | A2A | 2.50 | 2.90 | 3.30 | 2.80 | 50 % / 712 ms |

Caveat on this table: manifest v0's day-1 windows were selected using the partner's
reaction, which makes the human reference pass the timing rules by construction (the
paper's human reference scores 90 % / 78 %). Manifest v1 fixes this with user-cue-only
rules and a human review; on v1 the human reference scores Pause 90 %, Turn-taking 100 %,
Verbal Interruption 71 % against the paper's 90 % / 100 % / 70 %. See `STATUS.md` and
`docs/protocol.md` §10 for every known deviation from the paper.

Two findings so far that hold on both data sources: current API models do not use the
video channel on these dynamics (A2A scores ≥ AV2A almost everywhere), and no model
produces verbal backchannels ("mhm") while the user holds the floor.

## Cue signalling

An extension, not part of the VideoFDB paper's protocol (`docs/protocol.md`, section 11;
article: [openhri.ai/research/cue-signalling/](https://openhri.ai/research/cue-signalling/)).
The paper scores when an agent speaks and how its reply is rated. This measure asks whether the
agent's face, or its body where it has no face, shows its turn-taking intentions. A small judge, trained on people in conversation,
reads the agent's output video through a face tracker and answers five questions, each comparing
two kinds of moments of the same party:

| Question | True events | Non-events | Video read |
|---|---|---|---|
| Bid before a long utterance | first sound of the party's utterances of at least 1 s | listening moments at the same time since its last speech | 3 s ending 0.4 s before the moment |
| Bid before a short utterance | first sound of its utterances under 1 s | the same | the same |
| Turn end against pause, before the stop | utterance ends after which the other party speaks next within 2 s | utterance ends after which the same party resumes first within 2 s | 2 s ending 0.3 s before the last sound |
| Turn end against pause, in the silence | the same | the same | 2 s ending 0.3 s after the last sound |
| Turn end against mid-turn | turn ends of utterances of at least 2.3 s | moments at least 2.3 s into an utterance with at least 1 s still to come | 2 s ending 0.3 s before the moment |

The score is the AUC of the judge between a party's true events and its own non-events; 0.5 means
the video shows nothing. Judge trained on CANDOR, generation rows of the NVIDIA test split (121
clips), 95 % intervals from resampling clips:

| Party | Bid before a long utterance | Turn end against pause, in the silence |
|---|---|---|
| People of the clips (202 videos) | 0.73 [0.69, 0.77] | 0.81 [0.75, 0.86] |
| HeyGen LiveAvatar | 0.56 [0.52, 0.61] | 0.49 [0.40, 0.57] |
| Anam | 0.57 [0.52, 0.62] | too few pauses (8) |
| Tavus CVI | 0.55 [0.50, 0.60] | too few pauses (16) |
| VRM avatar driven by Moshi fine-tuned to announce its turns, live path | 0.89 [0.85, 0.92] | 0.57 [0.47, 0.68] |
| The same with the announcements hidden (control) | 0.52 [0.48, 0.56] | 0.53 [0.45, 0.60] |
| Simulated Unitree G1 driven by the same model, live path, through the channel map `g1_turn_bend` | 0.97 [0.95, 0.98] | 0.54 [0.43, 0.63] |
| The same with the announcements hidden (control) | 0.54 [0.50, 0.57] | 0.53 [0.44, 0.62] |

All five questions, both judges, the hold-out test and the limits: `results/cue_dimensions.md`,
`results/cue_judge_findings.md` and `results/vrm_moshi_cues.md`. The judge has not been validated
against human raters.

The judge files are on Hugging Face, with model cards:
[OpenHRI/cue-judge-candor](https://huggingface.co/OpenHRI/cue-judge-candor) (trained on the CANDOR
Corpus; conditions of the CANDOR Corpus License apply) and
[OpenHRI/cue-judge-seamless](https://huggingface.co/OpenHRI/cue-judge-seamless) (trained on
Seamless Interaction; CC BY-NC 4.0).

```bash
uv sync --extra lanes
```

```bash
hf download OpenHRI/cue-judge-candor --local-dir data/models
```

```bash
uv run ovfdb score-cues <run folder>
```

```bash
uv run ovfdb report <run folder> --cues <folder of the people's scores>
```

### Robots and other bodies without a face

A robot may have no eyes and no mouth and still show its turn-taking intentions with the movements
it can make. Such a body is scored on the same questions, by the same judge files, as people and
avatars. Two parts stand in for the face tracker:

```
video -> body reader (joint angles from pixels) -> channel map -> face track -> cue judge
```

**Channel map** (`ovfdb/score/body_map.py`, included). A table, declared per body, that says which
movement of the body fills which input of the judge, in one of three ways:

| Kind | Meaning |
|---|---|
| native | The body has the channel itself, for example a torso's direction as head direction, degree for degree |
| substituted | Another movement stands for a channel the body lacks. The body's declared range of that movement is laid onto the range measured on people for the replaced channel |
| rest | The body cannot show the channel. The input stays at people's resting value and carries no cue |

A map is declared before scoring and is stored with every score, so a result states which inputs
were native, substituted or left at rest. The scale of a substituted channel comes from people
(300 people of 150 CANDOR conversations), not from the body, so a map cannot be tuned to the judge.

The first map, `g1_turn_bend`, is for the Unitree G1, whose head is fixed to the torso:

| Judge input | Filled from | Kind |
|---|---|---|
| Head turn | Waist turn (`waist_yaw_joint`) | native |
| Mouth opening | Forward bend at the waist (`waist_pitch_joint`); 20 degrees of bend stand for people's usual opening while speaking | substituted |
| Eye direction in the head | None: without eyes the line of sight is the head direction | rest |
| Head pitch and roll, blinks | None | rest |

It is the counterpart of the client mapping `turn_bend` of
[pipecat-kinesics](https://github.com/OpenHRIai/pipecat-kinesics), which shows gaze on or off the
partner as a waist turn and the mouth's posture as a forward bend. A map for another body is a
JSON file of the same form (`body`, `about`, `columns`), passed by its path.

**Body reader** (`ovfdb/score/body_reader.py`, included as a prototype). It reads joint angles
from pixels alone: for each picture it draws the robot's published 3D model with MuJoCo and
searches for the joint angles at which the drawing matches the picture (overlap of the two
silhouettes, plus the distance between their edges). The first body is the Unitree G1, with its
waist turn and bend, right shoulder pitch and right elbow. For each clip of a run it writes
`lanes/body.npz`: `joints` (their names), `joints_deg` (pictures by joints, in degrees from the
rest pose, at 10 pictures per second), `fps` and `cost` (the match per picture, used to mark
pictures where the body was not found). Any other reader that writes this file can take its place.

```bash
scripts/fetch_g1_model.sh
```

```bash
uv run --extra robot python scripts/body_reader.py calibrate <picture or video of the robot at rest> --out my_camera.json
```

```bash
uv run --extra robot python scripts/body_reader.py check <folder of known poses> --camera my_camera.json
```

```bash
uv run --extra robot python scripts/body_reader.py run <run folder> --camera my_camera.json
```

```bash
uv run python scripts/body_face_track.py <run folder> --map g1_turn_bend
```

```bash
uv run ovfdb score-cues <run folder>
```

The first command downloads the G1 model from MuJoCo Menagerie (BSD-3-Clause, Unitree Robotics);
it is not included here. `calibrate` finds the camera once per view from a picture of the robot at
rest. `check` is the known-pose check: it reads pictures of the robot holding known joint angles
and prints, per joint, the degrees read per degree drawn. `run` reads every clip; the last two
commands write the face track and score the run without calling the face tracker. Two camera
calibrations for the robot pane of pipecat-kinesics are stored and can be named in place of a file:
`g1_kinesics_replay` and `g1_kinesics_live`. `scripts/g1_render.py` and
`scripts/g1_live_record.py` render and record that simulated G1.

What the reader was checked on, and its limits:

- **Known poses.** On 35 pictures of the simulated G1 holding known waist angles (turn up to 24
  degrees to either side, bend from −6 to 25 degrees), read as the runs are read (half size): 0.991 degrees read per
  degree drawn on the turn (median error 0.13 degrees, largest 0.52) and 1.012 on the bend (median
  error 0.11 degrees, largest 0.28).
- **Recordings.** Against the angles the simulation reached, which no score reads: median error
  0.12 to 0.13 degrees on the turn and 0.43 to 0.44 degrees on the bend, on the live recordings.
- **It needs a dark background**, a fixed camera and one body in the picture. The picture's
  silhouette is its largest bright region.
- **The search is local.** It starts from the previous picture's answer and is repeated from the
  rest pose when the match is poor; a large movement between two pictures can be lost.
- **Simulation only.** It has been run on a drawn robot, not on video of a physical one.
- **Readings depend slightly on the OpenCV version** (video decoding and edge detection): between
  two versions, the same clip differed by a mean 0.03 to 0.11 degrees and at most 1.1 degrees.
- A pose estimator trained on people (MediaPipe Pose Landmarker) failed the known-pose check on
  the G1 and is not used.

The simulated G1 scores above people on the bid (0.97 against 0.73). This is not a merit: the
simulated robot is still unless a cue moves it, so any movement separates a bid from listening.

## Quick start

Requirements: Python 3.12, [`uv`](https://docs.astral.sh/uv/), `ffmpeg`/`ffprobe` on PATH.

```bash
uv sync
cp .env.example .env        # GOOGLE_API_KEY, OPENAI_API_KEY; HF_TOKEN for the NVIDIA dataset
uv run pytest               # 160 tests, no network needed
```

### Score the real benchmark (needs NVIDIA access)

```bash
uv run ovfdb nvidia snapshot --split test            # gated download, ~5 GB
uv run ovfdb nvidia manifest --split test            # -> manifest/nvidia_test.jsonl (git-ignored)
uv run ovfdb run manifest/nvidia_test.jsonl --provider gemini_live --mode av --out runs_nv/gemini_live_av
uv run ovfdb score runs_nv/gemini_live_av --manifest manifest/nvidia_test.jsonl
uv run ovfdb report runs_nv/gt runs_nv/random runs_nv/gemini_live_av --manifest manifest/nvidia_test.jsonl --per-dynamic
```

### Use the open clip set

The repository ships only manifests (clip windows, labels, system prompts, captions,
review decisions). Media is re-cut locally from Meta's public mirror:

```bash
uv run ovfdb rebuild --manifest manifest/ovfdb_v1_reviewed.jsonl      # fetch + trim, deterministic
uv run ovfdb run manifest/ovfdb_v1_reviewed.jsonl --provider human_gt --mode av --out runs_v1/gt
uv run ovfdb run manifest/ovfdb_v1_reviewed.jsonl --provider openai_realtime --mode av --out runs_v1/openai_realtime_av
uv run ovfdb score runs_v1/openai_realtime_av --manifest manifest/ovfdb_v1_reviewed.jsonl
uv run ovfdb review --manifest manifest/ovfdb_v1_reviewed.jsonl        # annotator page on localhost
```

To mine new clips: `uv run ovfdb mine --dynamics all --limit 10 --tag v2 --manifest manifest/ovfdb_v2.jsonl`
(needs `GOOGLE_API_KEY` for the VLM check and captions, `OPENAI_API_KEY` for system prompts).

### Add an agent

Implement `ovfdb.harness.base.Agent` (`start`, `push_audio`, `push_frame`, `stop`; emit
`AudioOut` chunks with the time they were produced) and register it in
`ovfdb/harness/providers/__init__.py`. See `providers/gemini_live.py` (streaming video) and
`providers/openai_realtime.py` (frames as image items) for the two API styles.

## Layout

```
ovfdb/schema.py        shared contract: Sample, AgentRun, dynamics/axes/timing tables
ovfdb/data/            seamless.py (open clips, rebuild), nvidia.py (gated reference)
ovfdb/mine/            candidate finders, VLM verification, trimming, prompts, captions
ovfdb/harness/         real-time streamer, recorder, providers/
ovfdb/score/           asr, vad, timing (App. C.2), judge (App. F), report;
                       lanes (face tracker), cue_judge (cue signalling);
                       body_reader, body_map (bodies without a face)
release/               model cards of the cue judges published on Hugging Face
ovfdb/review/          human annotator page
manifest/              published manifests (Seamless-derived); NVIDIA manifests are git-ignored
results/               result tables with notes
docs/protocol.md       the protocol as implemented, with every deviation from the paper
docs/reference/        verbatim paper text (CC BY 4.0) and the project-page tables
```

## How this differs from the paper

- ASR is faster-whisper (paper: Parakeet); the AV captioner for the open set is Gemini Flash
  (paper: Qwen3.5 + Nemotron-Omni). On NVIDIA data the shipped Qwen captions are used.
- Agent speech segments come from VAD with ASR words attached, and the timing rules carry
  small tolerances; the judge payload adds evidence lines (cue, user speech state, annotated
  spans, timestamped transcript) on top of the paper's template. Rubric text is verbatim.
- The open clip set comes from studio face-to-face conversations, not video calls, and is
  mined by rules plus a VLM check plus a human review page, not a three-pass annotation.
- Not implemented yet: a second judge model for agreement numbers.

## Licences and attribution

Code: MIT (`LICENSE`). Data: see `LICENSE-DATA.md`. Manifests and everything derived from Seamless Interaction (windows, transcript
excerpts, prompts, captions, review decisions): CC BY-NC 4.0, with attribution to Meta AI's
Seamless Interaction dataset. The NVIDIA VideoFDB dataset is gated and non-redistributable;
this repository contains a loader only and never any of its media or annotations. Paper text
under `docs/reference/` is reproduced under its CC BY 4.0 licence.

The cue judges are published separately on Hugging Face under the terms stated in their model
cards (CANDOR Corpus License conditions; CC BY-NC 4.0 for the judge trained on Seamless
Interaction).

If you use this, please cite the VideoFDB paper (arXiv 2605.30256) and, for the open clip
set, Seamless Interaction (Meta AI, 2025).

## Status

`STATUS.md` is the live board: what is done, what is parked, open decisions, and the
exact next steps. `PLAN.md` and `plans/` describe the workstreams.
