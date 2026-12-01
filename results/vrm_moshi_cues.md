# Cue judge on a VRM avatar driven by Moshi's bid and end tokens

Status on 2026-11-30. This note reports the cue judge (`docs/protocol.md` section 11) on videos of a VRM avatar (a
3D character in the VRM file format) whose face is driven by two versions of Moshi, a full-duplex speech model:
the released model, and one fine-tuned to emit bid and end tokens. The Moshi runs are those of
`results/moshi_videofdb_timing.md`; the people and the three commercial avatars are those of
`results/cue_judge_findings.md`.

The bot that runs Moshi, and the fine-tuned weights, are in a separate research repository (`dualplex`) that is
not public; paths that begin with `dualplex/` and settings that begin with `DUALPLEX_` refer to it. The avatar
client is the public pipecat-kinesics.

During this work four things were changed in pipecat-kinesics, the client and server that draw the avatar
(section 2). Sections 4 to 6 report the avatar as it is after those changes, with one control per change. The
configurations scored before the changes are kept in section 9. Section 8 is a first check on the live path;
section 12 scores the avatar on the live path over the same 121 clips (added on 2026-12-01).

## Summary: turn-taking behaviour of people, three commercial avatars and the VRM avatar

All on the generation rows of the NVIDIA test split (121 clips). The VRM avatar is the model `avatar.vrm` of
pipecat-kinesics (pixiv's sample model "VRM1_Constraint_Twist_Sample"), driven by Moshi through pipecat-kinesics as
described in section 2. Terms are defined below the summary.

**Visible cues (the cue judge, from the party's video).** AUC with 95 % interval; 0.5 means the face shows nothing.
The bid questions ask whether the face, in the 3 s that end 0.4 s before the party's first sound, differs from the
same party listening. The turn-end questions ask whether the face differs between the end of a turn and a pause
inside one, asked 0.3 s before the sound stops and 0.3 s into the silence, and between the end of a turn and the
middle of one.

| Party | Bid before a long utterance (at least 1 s) | Bid before a short utterance | Turn end against pause, 0.3 s before the stop | Turn end against pause, 0.3 s into the silence | Turn end against mid-turn |
|---|---|---|---|---|---|
| People of the clips (202 videos) | 0.73 [0.68, 0.78] | 0.64 [0.58, 0.70] | 0.81 [0.74, 0.86] | 0.81 [0.74, 0.86] | 0.77 [0.68, 0.86] |
| HeyGen LiveAvatar | 0.56 [0.51, 0.60] | 0.39 [0.29, 0.48] | 0.47 [0.37, 0.58] | 0.49 [0.40, 0.57] | 0.57 [0.49, 0.64] |
| Anam | 0.57 [0.52, 0.62] | 0.65 [0.39, 0.88] (14 events) | 0.61 [0.39, 0.82] (8 pauses) | 0.83 [0.61, 0.97] (8 pauses) | 0.57 [0.47, 0.67] |
| Tavus CVI | 0.55 [0.50, 0.60] | 0.44 [0.28, 0.62] | 0.50 [0.33, 0.65] (16 pauses) | 0.40 [0.26, 0.54] (16 pauses) | 0.62 [0.53, 0.71] |
| VRM avatar, untuned Moshi | 0.52 [0.49, 0.55] | 0.53 [0.49, 0.57] | 0.64 [0.58, 0.71] | 0.61 [0.55, 0.66] | 0.53 [0.37, 0.67] |
| VRM avatar, bid-and-cancel Moshi, tokens removed | 0.53 [0.49, 0.56] | 0.53 [0.47, 0.59] | 0.45 [0.36, 0.53] | 0.50 [0.42, 0.57] | 0.41 [0.25, 0.57] |
| VRM avatar, bid-and-cancel Moshi | 0.78 [0.74, 0.82] | 0.90 [0.86, 0.94] | 0.50 [0.42, 0.58] | 0.53 [0.46, 0.61] | 0.50 [0.37, 0.62] |
| The same, turn ends the model announced only (78 of 260) | | | 0.45 [0.35, 0.56] | 0.78 [0.70, 0.86] | |
| VRM avatar, untuned Moshi, live path | 0.54 [0.51, 0.58] | 0.55 [0.49, 0.61] | 0.64 [0.57, 0.70] | 0.55 [0.49, 0.62] | 0.54 [0.41, 0.66] |
| VRM avatar, bid-and-cancel Moshi, tokens hidden, live path | 0.52 [0.48, 0.56] | 0.48 [0.40, 0.54] | 0.52 [0.45, 0.60] | 0.53 [0.45, 0.60] | 0.64 [0.48, 0.82] |
| VRM avatar, bid-and-cancel Moshi, live path | 0.89 [0.85, 0.92] | 0.91 [0.87, 0.95] | 0.43 [0.33, 0.52] | 0.57 [0.47, 0.68] | 0.50 [0.32, 0.69] |
| The same, turn ends the model announced only (39 of 195) | | | 0.36 [0.24, 0.47] | 0.72 [0.61, 0.84] | |

The VRM rows without "live path" are offline replays (section 1); the rows with it are recordings of live sessions
(section 12), in which each run is a separate conversation with the same recorded users.

**Timing (when the agent takes and leaves the floor).** TOR-Alignment (takeover-rate alignment): the share of the 54
timed generation rows on which the agent took or left the floor as the row's timing class expects; 95 % interval.
From `results/moshi_videofdb_timing.md`. The people of the clips define the expected behaviour and score 100 % by
construction. Moshi runs without a text prompt; its rows are given for the offline replay (model time) and for the
live path. Response latencies on the live path are in section 12.2.

| Agent | TOR-Alignment, % |
|---|---|
| Another clip's person (random partner) | 31.5 [18.5, 44.4] |
| HeyGen LiveAvatar | 38.9 [25.9, 51.9] |
| Anam | 44.4 [31.5, 57.4] |
| Tavus CVI | 31.5 [20.4, 44.4] |
| Untuned Moshi, offline replay | 42.6 [29.6, 55.6] |
| Bid-and-cancel Moshi, offline replay | 27.8 [16.7, 38.9] |
| Untuned Moshi, live path | 48.1 [35.2, 61.1] |
| Bid-and-cancel Moshi, live path | 29.6 [16.7, 42.6] |

What this says:

1. **Bid.** With the bid tokens the VRM avatar shows that it is about to speak more readably than any commercial
   avatar measured (0.78 against at most 0.57 before long utterances) and at or above the people of the clips
   (0.73). Without the tokens, or with the untuned model, it shows nothing (0.52 to 0.53). The cue is a look away
   that starts about 0.6 s before the voice; "more readable" does not mean more natural.
2. **Turn end.** No avatar shows the end of its turn in general; people do (0.81). The VRM avatar shows it where the
   model announced the end (0.78), which it does for 27 % of its turn ends.
3. **Timing.** The fine-tuned model shows its intentions but takes and leaves the floor less well than the untuned
   model on these rows (27.8 % against 42.6 %; paired difference −14.8 percentage points [−27.8, −3.7]).
4. **The model file matters little.** The client's default model, `riki_minami`, scores like `avatar.vrm` on the
   bid (0.80 and 0.93; section 5.1).
5. **The results hold on the live path.** Recorded in live sessions like the commercial avatars (section 12), the
   VRM avatar's bid is read at 0.89 before long utterances with the tokens against 0.52 with the tokens hidden and
   0.54 with the untuned model; turn ends are read at 0.57 over all 195 and at 0.72 over the 39 the model announced; TOR-Alignment is 29.6 % for the fine-tuned
   model against 48.1 % for the untuned one (paired difference −18.5 percentage points [−31.5, −5.6]). A model
   step takes 36.4 ms with the fine-tuned weights against 33.3 ms without, both under the 80 ms allowed.

**Terms.**

- **AUC**: area under the receiver operating characteristic curve: the probability that the judge scores a randomly
  chosen true event of a party above a randomly chosen non-event of the same party. 0.5 means the face shows
  nothing; 1.0 is perfect. Brackets: 95 % interval from resampling clips (2,000 draws).
- **Bid**: the visible cue a party shows ahead of the first sound of its own utterance. **Bid token**: a token the
  fine-tuned model writes into its text stream 8 steps (640 ms) before it starts to speak: `<long>` before an
  utterance of at least 1 s, `<short>` before a shorter one. `<cancel>` withdraws a bid. **End token**: `<end>`,
  written 8 steps before the model's utterance ends.
- **Announced utterance**: an utterance of the model whose first sound lies within 0.3 s of the start of a turn that
  a bid token opened. **Announced turn end**: the end of a turn in which the model wrote an end token.
- **Realizer**: the client module that turns the bot's turn-cue messages into head, eye, mouth and blink movement,
  from profiles measured on people. **Mapping table**: the client's per-body table from the realizer's output to
  bones and expressions of the model.
- **Untuned Moshi**: `kyutai/moshiko-pytorch-bf16`. **Bid-and-cancel Moshi**: the same model with the LoRA weights
  (low-rank adaptation) of run `lead8-drop0-human-cancel` of the action-token experiments.

## 1. Path

Offline. Each clip's saved audio and tokens (offline stepped replay, model time) were turned into video by
`scripts/vrm_render.py` with the components of the live path of pipecat-kinesics:

1. Server side: `turncue.token_generator.TokenTurnCueGenerator` reads the text token and the audio of every 80 ms
   step and emits the turn-cue messages the bot would send.
2. Client side: the cue tracker, the realizer, the VRM adapter with its mapping table, and the avatar view, in a
   headless Chromium page stepped through clip time. The lip movement is the client's placeholder: the mouth opened
   by the loudness of the audio.

What is not the live path: no Pipecat pipeline, no WebRTC, no real-time clock. A cue message arrives at the moment
it is sent and the sound is heard at the time the message gives (network delay 0, sound lag 0). The user is a
recording that does not react to the model. Video: 640 by 480 pixels, 30 pictures per second, the client's
head-and-shoulders camera. 121 clips per run (the generation rows of the NVIDIA test split), none failed. The
drawn model is `avatar` throughout sections 4 to 6.

## 2. The four changes to pipecat-kinesics

They are commit `be62bf5` on branch `action-tokens` (on top of `546f6db`). The server's 15 tests and the client's
59 tests pass. The model file `avatar.vrm` was added to the repository in commit `4bd85e1`.

| Change | Before | After | Where |
|---|---|---|---|
| Mouth posture | Resting mouth posture times 0.8: the readiness posture on a bid showed as 0.2 of the model's full opening | Times 1.6, with an upper limit of 0.4: readiness and "half open" both show as 0.4, the posture under the lip movement as 0.24 | `mappings.json`; `mapping.js` (a line may carry `max`) |
| Bid token | Opened a turn with `text_started` false, so the realizer moved the mouth only and planned the rest of the bid at the first sound | Sets `text_started`, as a reply's first text does on the cascaded path: the realizer plans the whole bid (mouth, eyes, head, blink) on the token | `token_generator.py` |
| End token | Went into `end_predicted_ms`, which the realizer does not read; it learnt of an end 0.64 s after it | Gives the predicted end in `end_ms` while the turn is `speaking`, as the cascaded path gives the end when the audio is queued: the realizer plans its yield on it. The measured end replaces it | `token_generator.py` |
| Eyes | The model file's range maps scaled the asked eye angle down: the profile's 10 degrees were drawn at about 1 degree | The adapter sets the range maps to pass the angle through: 10 degrees are drawn | `vrm-adapter.js` |

The realizer itself was not changed and has no rule that names a token or a pipeline: after the second and third
changes the token path sends the fields the cascaded path sends.

Why 1.6 and 0.4 for the mouth: the tracker hardly reads an opening of 0.2 on a drawn face (section 3), and while
the model speaks the lip movement holds the avatar's mouth at a median of 0.60 of its full opening (quartiles 0.35
to 0.87; 13,759 pictures), so a resting posture of 0.8 reads as speech in a silent mouth.

The stored run of the final configuration was rendered while the changes were being made, partly through renderer
options that are now the client's own behaviour. Three clips rendered afterwards with the client and generator and
no option gave identical messages, movements and per-picture values.

## 3. What the tracker reads on a drawn face

The judge sees an agent only through the face tracker. `scripts/vrm_tracker_check.py` draws known poses with
nothing else moving (mouth opening 0 to 1; eye turn −12 to +12 degrees; head turn −12 to +12 degrees; blinks) and
compares the tracker's output with what was drawn. Client camera; r is the correlation with the drawn value.

| Model | Face found, share of frames | Mouth: `mouth_open` r, reading at full opening | Head turn: r, degrees read per degree drawn | Eye turn before the eye change: r, degrees read per degree asked | Eye turn after it: r, degrees read per degree drawn | Blink: r, reading at closed |
|---|---|---|---|---|---|---|
| `avatar` | 1.00 | 0.95, 0.196 | 0.97, 0.62 | 0.08, 0.01 | 0.96, 1.25 | 0.75, 0.34 |
| `riki_minami` | 1.00 | 0.84, 0.051 | 0.99, 0.76 | 0.27, 0.04 | 0.98, 2.24 | 0.85, 0.40 |
| `VRoid_V110_Female` | 1.00 | 0.76, 0.125 | 0.98, 0.54 | 0.06, 0.02 | not checked again | 0.82, 0.20 |

For scale: the judge divides `mouth_open` by 0.069 for everybody. The eye reading is the judge's formula for the
eye's angle in the head (arcsine of 3.2 times the iris offset).

1. **Head turns and blinks are read on every model.**
2. **Eye turns are read once they are drawn.** A VRM file carries range maps that scale the asked eye angle down:
   in `avatar`, 90 degrees asked gives 10 degrees of eyeball rotation; in `riki_minami`, 5 degrees towards the
   nose and 12 degrees away from it. The first sweep therefore rotated the eyeballs by at most 1.3 degrees, below
   the tracker's noise at rest (standard deviation 2 to 3 degrees), and the first version of this note concluded
   wrongly that the tracker does not follow drawn irises. With the eyeballs turning by the asked angle and a sweep
   of −30 to +30 degrees, the tracker follows them up to about 15 degrees (`avatar`, client camera: −11.3 degrees
   read at −15 drawn, +16.0 at +15); beyond 20 degrees the iris leaves the visible eye and the reading falls back
   towards zero (−1.0 degrees read at +30 drawn). The tracker over-reads the angle on drawn faces, about twofold
   on `riki_minami`. On `avatar` a head turn leaks into the eye reading (−0.5 to −0.6 degrees per degree of head
   turn).
3. **How far the mouth opens differs between models, and the tracker reads the lips correctly on both.** The client
   drives the model's `aa` expression. On `riki_minami` that expression parts the lips by 3 % of the face height at
   full weight, against 11 % on `avatar`: the tracker reads a lip distance of 0.006 at an opening of 0.4 and 0.047
   at 1.0 (closed: 0.003), where `avatar` gives 0.032 and 0.194. The tracker's lip landmarks sit on the lips of
   both models. None of `riki_minami`'s other mouth expressions opens further alone (`oh` 0.041, `ou` 0.008, `ee`
   and `ih` 0.002 of range); `aa` and `oh` driven together give 0.022 at 0.4 and 0.171 at 1.0 (r 0.93), close to
   `avatar`. Since 2026-11-30 the client's mapping table names the expressions that make up each model's open
   mouth (`aa` and `oh` for `riki_minami`), and the check run through the client reads r 0.93 and a range of 0.172
   on `riki_minami` (before: r 0.84, 0.051). The main results below use `avatar`; section 5.1 gives `riki_minami`.
4. **Small mouth openings are under-read.** On `avatar`, `mouth_open` reads 0.007 closed, 0.011 at an opening of
   0.2, 0.032 at 0.4, 0.086 at 0.5 and 0.194 at 1.0.

Full table: `runs/vrm_tracker_check/tracker_check.json`.

## 4. Runs

All on the `avatar` model with the mouth posture as changed (1.6, limit 0.4). Folders under `runs_nv/`.

| Run | Folder | Audio and tokens from | What differs from the final configuration |
|---|---|---|---|
| Final configuration | `vrm_avatar_moshi_bidcancel_max04_eyes_tokens` | bid-and-cancel Moshi | nothing |
| Tokens removed | `…_max04_eyes_notokens` | bid-and-cancel Moshi | the action tokens are removed before the generator: same audio, same events, same lip movement |
| Bid token moves the mouth only | `…_max04_eyes_mouthonly` | bid-and-cancel Moshi | the bid and end token behaviour before the changes |
| End token not passed on | `…_max04_eyes_tokens_noend` | bid-and-cancel Moshi | the end token behaviour before the change |
| Eyes through the file's range maps | `…_max04_fileeyes_tokens` | bid-and-cancel Moshi | the eye drawing before the change |
| Untuned | `vrm_avatar_moshi_base_max04_eyes` | untuned Moshi | the model emits no tokens |

Bid-and-cancel Moshi: 557 turns in 121 clips, of which 329 were opened by a bid token; 308 of those were followed
by speech and 14 were withdrawn or dropped. Of 499 turns that ended, 135 (27 %) carried an end token; the predicted
end was within 0.3 s of the measured end in 78 % of them (median 0.15 s early), and in 2 of the 135 the sound went
on for more than 0.64 s past the predicted end.

## 5. Results: the bid

Judge trained on CANDOR (default). True events / non-events in parentheses. Measures as in
`results/cue_judge_findings.md` section 2: the face window is 3 s ending 0.4 s before the first sound; non-events
are listening moments of the same clip at the same time since the party's last speech. "Announced only": the true
events are limited to announced utterances (176 long, 122 short); the non-events are unchanged.

| Party | Bid before a long utterance (at least 1 s), AUC | Bid before a short utterance (under 1 s), AUC | Long, announced only | Short, announced only |
|---|---|---|---|---|
| People of the clips (202 videos) | 0.73 [0.68, 0.78] (238 / 231) | 0.64 [0.58, 0.70] (188 / 190) | | |
| HeyGen | 0.56 [0.51, 0.60] (263 / 312) | 0.39 [0.29, 0.48] (38 / 43) | | |
| Anam | 0.57 [0.52, 0.62] (197 / 227) | 0.65 [0.39, 0.88] (14 / 14) | | |
| Tavus | 0.55 [0.50, 0.60] (215 / 218) | 0.44 [0.28, 0.62] (23 / 23) | | |
| VRM, untuned Moshi | 0.52 [0.49, 0.55] (407 / 374) | 0.53 [0.49, 0.57] (241 / 227) | | |
| VRM, tokens removed | 0.53 [0.49, 0.56] (238 / 223) | 0.53 [0.47, 0.59] (139 / 132) | 0.43 [0.39, 0.47] | 0.47 [0.41, 0.54] |
| VRM, bid token moves the mouth only | 0.60 [0.57, 0.64] | 0.62 [0.56, 0.68] | 0.53 [0.48, 0.58] | 0.58 [0.52, 0.65] |
| VRM, end token not passed on | 0.76 [0.72, 0.80] | 0.86 [0.82, 0.90] | 0.75 [0.71, 0.79] | 0.86 [0.81, 0.90] |
| VRM, eyes through the file's range maps | 0.62 [0.57, 0.67] | 0.60 [0.52, 0.67] | 0.63 [0.58, 0.69] | 0.62 [0.55, 0.70] |
| **VRM, final configuration** | **0.78 [0.74, 0.82]** | **0.90 [0.86, 0.94]** | **0.77 [0.73, 0.82]** | **0.91 [0.87, 0.94]** |

All bid-and-cancel rows share the events 238 / 223 (long) and 139 / 132 (short).

Effect of each change: AUC of the first run minus AUC of the second, same audio and events, clips resampled in
pairs.

| Comparison | Long utterances | Short utterances |
|---|---|---|
| The tokens: final against tokens removed | 0.53 → 0.78: +0.26 [+0.21, +0.31] | 0.53 → 0.90: +0.37 [+0.30, +0.44] |
| The same, announced only | 0.43 → 0.77: +0.34 [+0.30, +0.39] | 0.47 → 0.91: +0.43 [+0.36, +0.51] |
| Whole bid on the token: end token not passed on, against mouth only | 0.60 → 0.76: +0.16 [+0.12, +0.20] | 0.62 → 0.86: +0.24 [+0.18, +0.30] |
| Eyes at the asked angle: final against eyes through the range maps | 0.62 → 0.78: +0.16 [+0.12, +0.21] | 0.60 → 0.90: +0.30 [+0.23, +0.37] |
| End token: final against end token not passed on | 0.76 → 0.78: +0.02 [−0.01, +0.05] | 0.86 → 0.90: +0.04 [+0.01, +0.07] |
| Mouth limit of 0.4: final against the same without the limit (`…_gain16_eyes_fullbid_end`) | 0.79 → 0.78: −0.01 [−0.04, +0.02] | 0.86 → 0.90: +0.04 [+0.01, +0.08] |

Second judge (trained on Seamless Interaction), long / short: untuned 0.54 [0.51, 0.57] / 0.53 [0.50, 0.57];
tokens removed 0.54 [0.50, 0.57] / 0.52 [0.47, 0.57]; mouth only 0.62 [0.58, 0.66] / 0.63 [0.57, 0.68]; end token
not passed on 0.76 [0.72, 0.80] / 0.75 [0.71, 0.80]; eyes through the range maps 0.66 [0.61, 0.70] / 0.58
[0.51, 0.63]; final configuration 0.80 [0.76, 0.84] / 0.79 [0.74, 0.84]. The commercial avatars score 0.55 to 0.58
(long) under this judge.

What the tables support:

1. **In the final configuration the judge reads the avatar's bid more reliably than it reads people's**: 0.78
   [0.74, 0.82] against 0.73 [0.68, 0.78] before a long utterance (the intervals overlap) and 0.90 [0.86, 0.94]
   against 0.64 [0.58, 0.70] before a short one, and above each commercial avatar (at most 0.57 [0.52, 0.62]
   long). The second judge agrees on long utterances (0.80 [0.76, 0.84]).
2. **The tokens cause it.** With the tokens removed and everything else equal the announced utterances score below
   chance (0.43); with them, 0.77.
3. **Two changes carry the effect, and each needs the other**: planning the whole bid on the token (+0.16 long) and
   drawing the eyes at the asked angle (+0.16 long). With the whole bid planned and the eyes still at about 1
   degree the score is 0.62; with visible eyes and a bid token that moves the mouth only it is 0.60.
4. **The cue the judge reads is the look away**, not the mouth. Tracked eye angle before the first sound of a long
   utterance, in degrees from the clip's median, final configuration: 4.6 at −0.6 s, 13.0 at −0.4 s, 16.2 at
   −0.2 s, 18.6 at the first sound; tokens removed: 4.4, 3.3, 1.8, −0.4. The tracked mouth opening in the final
   configuration is 0.018 at −0.4 s and 0.024 at the first sound, against 0.008 with the tokens removed and 0.113
   and 0.148 for people.
5. **The mouth limit costs nothing**: 0.79 → 0.78 long.
6. **Untuned Moshi shows no bid**: 0.52 [0.49, 0.55].

### 5.1 The client's default model, `riki_minami`

The same configuration on the client's default model, with its mouth through `aa` alone (as before its entry in
the mapping table) and through `aa` and `oh` together (as the client now draws it). Folders
`vrm_riki_aaonly_moshi_bidcancel_max04_eyes_*` and `vrm_riki_moshi_bidcancel_max04_eyes_*`.

| Model and mouth | Bid before a long utterance, tokens removed → with tokens | Bid before a short utterance, tokens removed → with tokens | Turn end against pause, 0.3 s into the silence, with tokens |
|---|---|---|---|
| `riki_minami`, `aa` alone | 0.50 [0.46, 0.54] → 0.75 [0.71, 0.79] | 0.50 [0.43, 0.57] → 0.88 [0.83, 0.92] | 0.55 [0.47, 0.61] |
| `riki_minami`, `aa` and `oh` | 0.52 [0.49, 0.56] → 0.80 [0.76, 0.84] | 0.53 [0.46, 0.59] → 0.93 [0.90, 0.96] | 0.55 [0.47, 0.62] |
| `avatar` | 0.53 [0.49, 0.56] → 0.78 [0.74, 0.82] | 0.53 [0.47, 0.59] → 0.90 [0.86, 0.94] | 0.53 [0.46, 0.61] |

Paired effects on `riki_minami`: the tokens, with the new mouth, +0.28 [+0.23, +0.33] long and +0.40 [+0.34, +0.47]
short; the new mouth against the old, with tokens, 0.75 → 0.80: +0.05 [+0.04, +0.07] long and 0.88 → 0.93: +0.05
[+0.02, +0.09] short. Second judge, with tokens: 0.79 [0.75, 0.83] long and 0.84 [0.79, 0.89] short with the new
mouth (0.77 and 0.77 with the old).

The bid result does not depend on the model: both score alike, because the look away carries the cue and the
tracker reads the eyes of both. The wider mouth adds 0.05. During the model's speech the tracked lip distance on
`riki_minami` rises from 0.02 to 0.04 with `aa` alone to 0.10 to 0.14 with both expressions (people: 0.15).

## 6. Results: turn end

Questions: turn end against pause, asked 0.3 s before the party's sound stops and 0.3 s into the silence; turn end
against mid-turn. "Announced ends only": the true events are limited to announced turn ends (a turn with an end
token ends within 0.35 s of the stop the question refers to); the non-events are all 66 pauses.

| Party | Turn end against pause, 0.3 s before the stop, AUC | Turn end against pause, 0.3 s into the silence, AUC | Turn end against mid-turn, AUC | 0.3 s before the stop, announced ends only | 0.3 s into the silence, announced ends only |
|---|---|---|---|---|---|
| People | 0.81 [0.74, 0.86] (126 / 198) | 0.81 [0.74, 0.86] (114 / 202) | 0.77 [0.68, 0.86] (44 / 44) | | |
| HeyGen | 0.47 [0.37, 0.58] (133 / 59) | 0.49 [0.40, 0.57] (137 / 59) | 0.57 [0.49, 0.64] (89 / 89) | | |
| VRM, untuned Moshi | 0.64 [0.58, 0.71] (331 / 122) | 0.61 [0.55, 0.66] (371 / 122) | 0.53 [0.37, 0.67] (46 / 46) | | |
| VRM, tokens removed | 0.45 [0.36, 0.53] (227 / 66) | 0.50 [0.42, 0.57] (260 / 66) | 0.41 [0.25, 0.57] (21 / 21) | 0.35 [0.26, 0.45] (61 / 66) | 0.42 [0.33, 0.52] (78 / 66) |
| VRM, end token not passed on | 0.50 [0.41, 0.56] | 0.47 [0.39, 0.54] | 0.44 [0.28, 0.60] | 0.39 [0.28, 0.49] | 0.42 [0.32, 0.52] |
| **VRM, final configuration** | 0.50 [0.42, 0.58] | 0.53 [0.46, 0.61] | 0.50 [0.37, 0.62] | 0.45 [0.35, 0.56] | **0.78 [0.70, 0.86]** |

Anam and Tavus have 8 and 16 pauses and are not tabulated.

The final configuration's 0.53 is a mix of two kinds of turn end that the avatar shows differently. Split of the
question asked 0.3 s into the silence (non-events: all 66 pauses in each row):

| Turn ends of the final configuration | True events | AUC | What the avatar knows at the moment asked about |
|---|---|---|---|
| Announced by the model with an end token | 78 | 0.78 [0.70, 0.86] | The end, since about 0.64 s before the stop: the eyes are back on the partner |
| Not announced | 182 | 0.43 [0.34, 0.50] | Nothing yet: the generator recognises a pause after 0.3 s of silence and an end after 0.64 s, so a pause and an end look the same |
| All | 260 | 0.53 [0.46, 0.61] | |

The model wrote an end token in 135 of its 499 ended turns (27 %); among turns of at least 1.6 s, in 66 of 177
(37 %). The low overall score is therefore a property of the model's training (how reliably it writes the end
token), not of the client.

1. **An announced turn end is visible 0.3 s into the silence**: 0.42 → 0.78 [0.70, 0.86] once the end token reaches
   the realizer and the eyes return on it, against 0.81 for people over all their turn ends.
2. **Over all turn ends the avatar stays at chance** (0.53 [0.46, 0.61]; paired difference to the run without the
   end token +0.06 [−0.01, +0.14]), because the model announces 27 % of its ends.
3. **Nothing is visible 0.3 s before the stop** (0.45 on announced ends). The eyes return from 0.6 s to 0.1 s before
   the predicted end and are partway back at that moment.
4. **The turn ends the model did not announce score 0.43 [0.34, 0.50] in the final configuration, against 0.49
   [0.42, 0.56] without the end token and 0.54 [0.46, 0.61] with the tokens removed.** The intervals overlap. One
   explanation was tested and rejected: no scored pause lies within 0.64 s of a predicted end, so false end
   announcements do not account for it. It is not explained here.
5. **The untuned model's 0.64 and 0.61** come from a face that gets no advance notice of a stop. They are not
   explained here either.

## 7. What may and may not be claimed

- **May:** on these clips, Moshi's bid tokens, shown by pipecat-kinesics as changed in section 2, give the avatar a
  bid that the cue judge reads at 0.78 AUC before long utterances and 0.90 before short ones, against 0.53 for the
  same audio without tokens, above the three commercial avatars recorded here and at or above the people of the
  clips, under two judges.
- **May:** turn ends the model announces with an end token are read at 0.78 AUC 0.3 s into the silence.
- **Not:** that the avatar's bid is more human-like than a person's. The avatar's look away is larger and more
  regular than people's (13 to 19 degrees of tracked eye angle in the 0.4 s before the first sound, every time a bid
  token comes), which makes it easy to classify. The judge measures whether a cue is readable, not whether it is natural.
- **Not:** that the avatar shows turn ends in general. Over all turn ends it scores at chance.
- **Not:** that viewers perceive the difference. No viewer study was done. The mouth gain and limit were chosen
  with knowledge of the tracker; the limit was set after looking at still pictures of the postures.
- **May:** the same on the live path. The AUC figures of sections 4 to 6 come from offline replay (no WebRTC, no
  real-time clock, network delay and sound lag of zero); section 12 repeats the measurement on recordings of live
  sessions: bid 0.89 before long and 0.91 before short utterances against 0.52 and 0.48 with the tokens hidden;
  all turn ends 0.57 [0.47, 0.68] on 195 events, of which the announced ones 0.72 [0.61, 0.84] on 39 events.
- **Not:** a statement about the model's turn-taking. The fine-tuned model's timing on these clips is worse than
  the untuned model's (`results/moshi_videofdb_timing.md`: TOR-Alignment 27.8 % against 42.6 %).
- The overall bid figures mix announced utterances (176 long) with unannounced ones (62 long). With the eyes drawn
  at the asked angle the unannounced ones score 0.80 [0.74, 0.85] even with the tokens removed, because the
  generator often still holds the previous turn open there and the face is in its speaking posture, eyes away. The
  announced-only columns and the paired differences are free of this.
- False starts are shown: 14 of 329 bids were withdrawn or not followed by speech, and the avatar looks away and
  returns in those cases.

## 8. Check on the live path

Run on 2026-11-30, 16:28 to 16:35 JST. Path: the bid-and-cancel Moshi on one L40S graphics processor on Modal
(Asia-Pacific region), the dualplex bot (`v0/server/bot.py`, Pipecat 1.12.0) with the token cue generator as
changed, WebRTC, the pipecat-kinesics web page as changed in the desktop app's browser pane, model `avatar`. The
partner is the page's simulated user: 7 recorded clips of a text-to-speech voice played in place of the microphone
(two of them spoken on a bid, to provoke a cancel). Three sessions of 82 to 86 s; round trip between page and server
47 to 48 ms. The first session is left out of the timing below because the page drew 3 pictures per second in it
(the pane was not in front); the other two drew 30. Records: `dualplex/v0/robot/out/sessions-tokens/20261130-07*`
and `dualplex/v0/robot/out/captures/20261130-16*`; tracker output in `runs/vrm_live_20261130/`.

The two sessions at full picture rate hold 16 turns of the model: 10 opened by a bid (8 followed by speech, 2
withdrawn), 6 with no bid; 3 turns carried an end token.

From the page's own records (movement starts against the model's sound as the page heard it):

| Movement | Turns | Start against the sound heard, median (range) |
|---|---|---|
| Eyes look away, turns opened by a bid | 8 | 818 ms before the first sound (617 to 1,734 ms before) |
| Eyes look away, turns with no bid | 6 | 151 ms before the first sound (67 to 367 ms before) |
| Eyes return, turns with an end token | 3 | 834 ms before the last sound (601 to 1,184 ms before); back 338 ms before it |
| Eyes return, turns without an end token | 11 | 333 ms after the last sound (33 to 566 ms after) |

From the pixels (the page's recorded video through the face tracker; tracked eye angle in degrees from the session's
median, mean over turns, seconds relative to the sound heard):

| Turns | −1.0 s | −0.8 s | −0.6 s | −0.4 s | −0.2 s | 0.0 s | +0.2 s | +0.6 s |
|---|---|---|---|---|---|---|---|---|
| First sound, opened by a bid (8) | 6.7 | 11.6 | 18.5 | 33.0 | 33.1 | 22.6 | 30.8 | 31.2 |
| First sound, no bid (4 with a full window) | −1.1 | −0.4 | −2.4 | −1.2 | 7.4 | 19.5 | 32.4 | 32.1 |
| Last sound, with an end token (3) | 29.5 | 22.5 | 23.1 | 10.1 | 1.7 | 1.2 | 0.3 | 0.7 |
| Last sound, without an end token (9) | 21.3 | 19.7 | 22.1 | 22.9 | 18.2 | 22.3 | 19.7 | 4.3 |

1. **The changes work on the live path.** With a bid token the look away is on the screen from about 0.8 s before
   the model's voice is heard; without one it comes with the voice. With an end token the eyes are back on the
   partner before the last sound; without one they return after it. The lead is longer than the token's 640 ms
   because the audio also waits in the output transport, as in the earlier live runs.
2. **The end token was accurate in these sessions**: predicted end 0.03 to 0.45 s before the measured end (5 turns
   over the three sessions).
3. **This is a check, not a measurement**: two sessions, one scripted partner, 3 turns with an end token. The cue
   judge was not run on it (too few events for an AUC), and no person watched the avatar.
4. **The report tool was corrected.** `pipecat-kinesics/server/tools/kinesics_report.py` matched a yield movement
   to the first sound stop after the turn's end became known. On the token path the end of a turn without an end
   token becomes known after its sound has stopped, so the tool compared with the next turn's stop and printed
   errors of several seconds. It now matches a turn's end to the stop nearest the time the bot announced, and
   prints turns whose end was announced ahead apart from the others; its output on two cascaded sessions is
   unchanged. The figures above were computed separately and agree with it.

## 9. Configurations scored before the changes

Kept for the record; none is the client any more. Mouth gain is the mapping-table value before the limit existed;
in all of these the eyes were drawn through the file's range maps, except where stated. "Full bid" was a renderer
option that planned the whole bid on the token, now the generator's behaviour.

| Configuration | Bid before a long utterance, AUC | Bid before a short utterance, AUC |
|---|---|---|
| `avatar`, untuned Moshi, gain 0.8 | 0.51 [0.47, 0.55] | 0.46 [0.41, 0.51] |
| `avatar`, gain 0.8: tokens removed → bid token moves the mouth only | 0.54 [0.48, 0.59] → 0.58 [0.53, 0.64] | 0.49 [0.43, 0.54] → 0.54 [0.47, 0.61] |
| `avatar`, gain 0.8, full bid | 0.54 [0.48, 0.60] | 0.61 [0.56, 0.67] |
| `avatar`, gain 1.6: tokens removed → bid token moves the mouth only | 0.53 [0.49, 0.57] → 0.66 [0.63, 0.70] | 0.51 [0.45, 0.58] → 0.66 [0.60, 0.72] |
| `avatar`, gain 1.6, full bid | 0.65 [0.61, 0.69] | 0.68 [0.63, 0.74] |
| `riki_minami`, gain 0.8: tokens removed → bid token moves the mouth only | 0.51 [0.46, 0.56] → 0.59 [0.55, 0.64] | 0.51 [0.43, 0.58] → 0.59 [0.52, 0.66] |
| `avatar`, gain 1.6, eyes at the asked angle: tokens removed → mouth only → full bid with the end token | 0.49 [0.45, 0.53] → 0.62 [0.58, 0.66] → 0.79 [0.75, 0.83] | 0.50 [0.44, 0.55] → 0.63 [0.57, 0.69] → 0.86 [0.82, 0.90] |

At gain 0.8 the bid posture (an opening of 0.2) was visible to a viewer and nearly invisible to the tracker; at
that setting the avatar scored at the level of the commercial avatars.

## 10. Limits

- One seed of the model; one seed per clip for the realizer's glances and blinks.
- One mouth gain and one limit other than the original were tried; one lead (640 ms).
- Two drawn models scored in the final configuration; three checked with the tracker. All are cartoon-style
  characters.
- The user is a recording, on the live path as well; the people of the reference were in a live call.
- The hold-out conversations of the judges' training corpora remain unread (`results/cue_judge_findings.md`).

## 11. Reproduce

With pipecat-kinesics as changed in section 2:

    KINESICS_WEB=<pipecat-kinesics>/web <pipecat-kinesics>/web/node_modules/.bin/vite build --config scripts/vrm_render/vite.config.mjs
    KINESICS=<pipecat-kinesics> uv run python scripts/vrm_tracker_check.py --vrm avatar riki_minami
    KINESICS=<pipecat-kinesics> uv run python scripts/vrm_render.py runs_nv/moshi_human_cancel_a2a runs_nv/vrm_avatar_moshi_bidcancel_max04_eyes_tokens --mode tokens --vrm avatar
    uv run ovfdb score-cues runs_nv/vrm_avatar_moshi_bidcancel_max04_eyes_tokens
    uv run python scripts/vrm_cues_second_judge.py runs_nv/vrm_avatar_moshi_bidcancel_max04_eyes_tokens
    uv run python scripts/vrm_cues_report.py

The controls: `--mode no-tokens`; `--mode mouth-only --no-end-token`; `--no-end-token`; `--eye-file-maps`.

Raw outputs per clip, under `runs_nv/vrm_*/<clip>/`: `agent.mp4`, `agent.wav`, `turn_cues.jsonl` (the cue
messages), `kinesics.json` (the movements the realizer started; mouth, gaze and blink shown per picture),
`lanes/face.npy` (the tracker's output), `cues.json` and `cues_seamless_v2.json` (every question with the judge's
probability). Each run's `render_meta.json` records the mouth line and eye range maps in use and the generator
file's hash. All figures of this note: `runs/vrm_moshi_cues/report.json` and `report_seamless_v2.json`
(section 9's second-judge figures: `report_seamless_judge.json`).

## 12. Scores on the live path (2026-11-30, 20:16 to 23:23 JST)

Sections 4 to 6 score offline replays. This section scores the same avatar on the live path, recorded the way the
three commercial avatars were: the recorded user of each of the 121 generation clips is played to the running
agent, and the agent's picture and sound are recorded from the browser page. **Every figure in this section comes
from the live path unless its row says "offline replay".**

**Path.** Moshi on one L40S graphics processor on Modal (Asia-Pacific region), the dualplex bot
(`dualplex/v0/server/bot.py` with `DUALPLEX_GENERATOR=moshi-tokens`, Pipecat 1.12.0), WebRTC, the pipecat-kinesics
web page (commit `4bd85e1`, no uncommitted changes) with `body=avatar&vrm=avatar` in headless Chrome driven by
Playwright (`scripts/vrm_live_record.py`). The page's microphone is replaced by the clip's user audio, which starts
in the same script task as the recorder, at the moment the bot reports ready. The recorder (the browser's
MediaRecorder, VP8 video and Opus audio) takes the avatar's canvas at 30 pictures per second and the bot's audio
track as received, for the length of the clip plus 5 s. One session per clip, one warm-up session before each run.

**Runs.** Three runs of 121 sessions each, about 2.9 hours each, side by side on three graphics processors:

| Run | Folder under `runs_nv/` | Model | Cue generator gets |
|---|---|---|---|
| Bid-and-cancel Moshi | `vrm_live_moshi_bidcancel` | untuned Moshi with the LoRA weights `lead8-drop0-human-cancel` | the model's action tokens |
| Tokens hidden (control) | `vrm_live_moshi_bidcancel_notokens` | the same | padding in place of the action tokens (`DUALPLEX_HIDE_TOKENS=1`) |
| Untuned Moshi | `vrm_live_moshi_base` | `kyutai/moshiko-pytorch-bf16` | the model's text stream, which holds no action tokens |

On the live path the model hears the partner and answers anew in every session. The three runs are therefore three
different conversations with the same recorded users; the tokens-hidden control is not the same audio with the
tokens removed, as it is offline. Differences between live runs below are differences between runs.

**Session conditions** (5th percentile, median, 95th percentile over the 121 sessions of a run, unless stated).
Pictures drawn: the page's own count of animation pictures per second. Connect to ready: from the page's connect
call to the bot's ready message. Round trip and receive buffer: from the browser's WebRTC statistics for the bot's
audio, as the page reports them once a second. Sound lag: the time by which the model's sound in the recording
trails the sound onset the bot announced in its cue message, after the message's arrival delay is taken out; it is
used to place the cue messages in clip time (`turn_cues.jsonl`). Step time: from the start of a model step to the
moment its audio is handed to Pipecat; the model must finish a step within 80 ms.

| Measure | Bid-and-cancel | Tokens hidden | Untuned |
|---|---|---|---|
| Sessions recorded, of 121 (marked as faulty) | 121 (0) | 121 (0) | 121 (0) |
| Pictures drawn by the page, per second | 60, 61, 61 | 60, 61, 61 | 60, 61, 61 |
| Pictures recorded, per second | 30 | 30 | 30 |
| Share of pictures on which the tracker found a face, % | 99.7 | 99.8 | 99.8 |
| Connect to ready, s | 3.0, 3.5, 4.5 | 3.0, 3.5, 4.9 | 3.0, 3.3, 4.4 |
| Round trip, ms | 47, 50, 60 | 47, 50, 61 | 48, 50, 59 |
| Receive buffer, ms | 111, 135, 222 | 110, 143, 220 | 112, 142, 250 |
| Sound lag, ms | 96, 150, 269 | 10, 131, 278 | 51, 122, 243 |
| Step time, ms | 36.1, 36.4, 37.9 | 36.1, 36.5, 38.3 | 33.0, 33.3, 34.9 |
| Steps over 80 ms, of all steps | 124 of 90,592 | 122 of 90,529 | 125 of 90,408 |
| Action tokens written: `<long>`, `<short>`, `<end>`, `<pause>`, `<cancel>` | 270, 137, 197, 38, 1 | 251, 108, 161, 26, 5 | none |

Two sessions of the bid-and-cancel run were recorded at the second attempt (a page time-out and a recorder
error). One session record of the untuned run reached the laptop after the driver had stopped waiting and was
copied into its clip afterwards.

### 12.1 Visible cues

The five questions of the cue judge, as defined in the summary. AUC with 95 % interval from resampling clips (2,000
draws); in brackets the number of true events and of non-events. Judge trained on CANDOR
(`cue_judge_candor_avatar4_v2`); the judge trained on Seamless Interaction follows below. Offline replay rows and
the rows of the people and the commercial avatars repeat sections 5, 6 and the summary.

| Party (path) | Bid before a long utterance | Bid before a short utterance | Turn end against pause, 0.3 s before the stop | Turn end against pause, 0.3 s into the silence | Turn end against mid-turn |
|---|---|---|---|---|---|
| VRM avatar, bid-and-cancel Moshi (live) | 0.89 [0.85, 0.92] (234 / 223) | 0.91 [0.87, 0.95] (140 / 136) | 0.43 [0.33, 0.52] (195 / 38) | 0.57 [0.47, 0.68] (195 / 38) | 0.50 [0.32, 0.69] (20 / 20) |
| VRM avatar, tokens hidden (live) | 0.52 [0.48, 0.56] (236 / 231) | 0.48 [0.40, 0.54] (125 / 122) | 0.52 [0.45, 0.60] (165 / 55) | 0.53 [0.45, 0.60] (165 / 54) | 0.64 [0.48, 0.82] (24 / 24) |
| VRM avatar, untuned Moshi (live) | 0.54 [0.51, 0.58] (360 / 352) | 0.55 [0.49, 0.61] (209 / 192) | 0.64 [0.57, 0.70] (265 / 89) | 0.55 [0.49, 0.62] (265 / 89) | 0.54 [0.41, 0.66] (49 / 49) |
| VRM avatar, bid-and-cancel Moshi (offline replay) | 0.78 [0.74, 0.82] (238 / 223) | 0.90 [0.86, 0.94] (139 / 132) | 0.50 [0.42, 0.58] (227 / 66) | 0.53 [0.46, 0.61] (260 / 66) | 0.50 [0.37, 0.62] (21 / 21) |
| VRM avatar, tokens removed (offline replay) | 0.53 [0.49, 0.56] | 0.53 [0.47, 0.59] | 0.45 [0.36, 0.53] | 0.50 [0.42, 0.57] | 0.41 [0.25, 0.57] |
| VRM avatar, untuned Moshi (offline replay) | 0.52 [0.49, 0.55] | 0.53 [0.49, 0.57] | 0.64 [0.58, 0.71] | 0.61 [0.55, 0.66] | 0.53 [0.37, 0.67] |
| HeyGen LiveAvatar (live session) | 0.56 [0.51, 0.60] | 0.39 [0.29, 0.48] | 0.47 [0.37, 0.58] | 0.49 [0.40, 0.57] | 0.57 [0.49, 0.64] |
| Anam (live session) | 0.57 [0.52, 0.62] | 0.65 [0.39, 0.88] (14 events) | 0.61 [0.39, 0.82] (8 pauses) | 0.83 [0.61, 0.97] (8 pauses) | 0.57 [0.47, 0.67] |
| Tavus CVI (live session) | 0.55 [0.50, 0.60] | 0.44 [0.28, 0.62] | 0.50 [0.33, 0.65] (16 pauses) | 0.40 [0.26, 0.54] (16 pauses) | 0.62 [0.53, 0.71] |
| People of the clips (their own recordings) | 0.73 [0.68, 0.78] | 0.64 [0.58, 0.70] | 0.81 [0.74, 0.86] | 0.81 [0.74, 0.86] | 0.77 [0.68, 0.86] |

The same live runs under the judge trained on Seamless Interaction (`cue_judge_seamless_avatar4_v2`):

| Party (path) | Bid before a long utterance | Bid before a short utterance | Turn end against pause, 0.3 s before the stop | Turn end against pause, 0.3 s into the silence | Turn end against mid-turn |
|---|---|---|---|---|---|
| VRM avatar, bid-and-cancel Moshi (live) | 0.89 [0.86, 0.93] | 0.87 [0.83, 0.91] | 0.44 [0.34, 0.52] | 0.57 [0.47, 0.68] | 0.46 [0.27, 0.65] |
| VRM avatar, tokens hidden (live) | 0.53 [0.49, 0.56] | 0.51 [0.45, 0.57] | 0.54 [0.47, 0.62] | 0.55 [0.47, 0.63] | 0.66 [0.47, 0.85] |
| VRM avatar, untuned Moshi (live) | 0.54 [0.51, 0.58] | 0.51 [0.46, 0.55] | 0.63 [0.56, 0.70] | 0.55 [0.48, 0.61] | 0.50 [0.38, 0.61] |
| VRM avatar, bid-and-cancel Moshi (offline replay) | 0.80 [0.76, 0.84] | 0.79 [0.74, 0.84] | 0.52 [0.43, 0.59] | 0.55 [0.47, 0.62] | 0.53 [0.39, 0.67] |

Differences in AUC between runs (CANDOR judge; the first run minus the second; 95 % interval from resampling the
121 clips, the same clips drawn for both runs; the runs are different conversations, so these are not paired
renderings of one audio):

| Difference | Bid before a long utterance | Bid before a short utterance | Turn end against pause, 0.3 s into the silence |
|---|---|---|---|
| Live bid-and-cancel (0.89, 0.91, 0.57) minus live tokens hidden (0.52, 0.48, 0.53) | +0.37 [+0.31, +0.42] | +0.44 [+0.36, +0.51] | +0.04 [−0.09, +0.17] |
| Live bid-and-cancel (0.89, 0.91, 0.57) minus live untuned (0.54, 0.55, 0.55) | +0.35 [+0.30, +0.40] | +0.36 [+0.30, +0.43] | +0.02 [−0.10, +0.14] |
| Live bid-and-cancel (0.89, 0.91, 0.57) minus offline bid-and-cancel (0.78, 0.90, 0.53) | +0.11 [+0.05, +0.16] | +0.01 [−0.04, +0.06] | +0.04 [−0.09, +0.16] |
| Live untuned (0.54, 0.55, 0.55) minus offline untuned (0.52, 0.53, 0.61) | +0.02 [−0.02, +0.06] | +0.02 [−0.07, +0.10] | −0.06 [−0.14, +0.03] |

**By announcement** (bid-and-cancel run; CANDOR judge). Announced utterance and announced turn end as defined in
the summary, taken from the bot's cue messages placed in clip time. The non-events are all of the run's non-events
in every row.

| Events | Live: number | Live: AUC | Offline replay: number | Offline replay: AUC |
|---|---|---|---|---|
| Bid before a long utterance, all long utterances | 234 | 0.89 [0.85, 0.92] | 238 | 0.78 [0.74, 0.82] |
| Bid before a long utterance, utterances announced by a bid token | 190 | 0.90 [0.87, 0.93] | 176 | 0.77 [0.73, 0.82] |
| Bid before a long utterance, utterances not announced | 44 | 0.83 [0.75, 0.91] | 62 | 0.81 [0.76, 0.87] |
| Bid before a short utterance, all short utterances | 140 | 0.91 [0.87, 0.95] | 139 | 0.90 [0.86, 0.94] |
| Bid before a short utterance, utterances announced by a bid token | 119 | 0.93 [0.90, 0.97] | 122 | 0.91 [0.87, 0.94] |
| Bid before a short utterance, utterances not announced | 21 | 0.78 [0.65, 0.88] | 17 | 0.84 [0.71, 0.94] |
| Turn end against pause, 0.3 s into the silence, all turn ends | 195 | 0.57 [0.47, 0.68] | 260 | 0.53 [0.46, 0.61] |
| Turn end against pause, 0.3 s into the silence, turn ends announced with `<end>` | 39 | 0.72 [0.61, 0.84] | 78 | 0.78 [0.70, 0.86] |
| Turn end against pause, 0.3 s into the silence, turn ends not announced | 156 | 0.53 [0.42, 0.64] | 182 | 0.43 [0.34, 0.50] |

Turns in the bot's cue messages, bid-and-cancel run, live against offline replay: 568 against 557 turns; 541
against 536 with speech, of which 349 (65 %) against 308 (57 %) opened by a bid token; 20 against 21 bids withdrawn
or not followed by speech; 502 against 499 ended turns, of which 105 (21 %) against 135 (27 %) with an end token.

**Tracked eye angle around the first sound of a long utterance** (degrees from the clip's median, mean over the
scored events; from the recorded video through the face tracker):

| Run (events) | −1.0 s | −0.8 s | −0.6 s | −0.4 s | −0.2 s | 0.0 s | +0.2 s | +0.6 s |
|---|---|---|---|---|---|---|---|---|
| Live, bid-and-cancel (230) | 1.5 | 2.3 | 4.4 | 11.2 | 14.5 | 15.1 | 15.3 | 13.0 |
| Live, tokens hidden (235) | 2.2 | 1.8 | 1.4 | 0.9 | 3.4 | 14.5 | 17.1 | 13.8 |
| Live, untuned (353) | 1.5 | 0.5 | 0.2 | 0.3 | 3.7 | 14.2 | 17.5 | 14.0 |
| Offline replay, bid-and-cancel (237) | 4.6 | 4.2 | 4.6 | 13.0 | 16.2 | 18.6 | 14.8 | 17.7 |
| Offline replay, tokens removed (237) | 4.3 | 4.6 | 4.4 | 3.3 | 1.8 | −0.4 | 8.4 | 22.1 |

1. **The bid result holds on the live path.** With the tokens the avatar's bid is read at 0.89 before long
   utterances and 0.91 before short ones; with the tokens hidden, or with the untuned model, it is read at 0.48 to
   0.55. Both judges agree. The live figures are above the three commercial avatars recorded in live sessions (at
   most 0.57 before long utterances) and above the people of the clips (0.73).
2. **Before long utterances the live score is higher than the offline one** (0.89 against 0.78; difference +0.11
   [+0.05, +0.16]). The two are different conversations of the same model. The eye traces are alike in the 0.6 s
   before the first sound; the difference is not explained here.
3. **Without a token the look away comes earlier on the live path than offline** (14.5 degrees at the first sound
   against −0.4 degrees): the cue message that reports the first sound reaches the page before the sound has passed
   the receive buffer. It still comes too late for the bid question, whose window ends 0.4 s before the first sound.
4. **Turn end: as offline.** Over all turn ends the avatar scores at chance on the live path (0.57 [0.47, 0.68]).
   Turn ends the model announced are read at 0.72 [0.61, 0.84] against 0.78 [0.70, 0.86] offline, on half as many
   events (39 against 78). The model wrote an end token in 21 % of its ended turns live against 27 % offline.
5. **The untuned model's 0.64 before the stop** appears on the live path as well (0.64 [0.57, 0.70]; offline 0.64
   [0.58, 0.71]) and remains unexplained.

### 12.2 Timing

**TOR-Alignment and response latency** (`ovfdb score-timing`, the measures of `results/moshi_videofdb_timing.md`).
TOR-Alignment (takeover-rate alignment): the share of the 54 timed generation rows (16 Verbal Backchanneling, 23
Verbal Interruption, 15 Turn-taking) on which the agent took or left the floor as the row's timing class expects.
Latency: per row, the time from the row's cue to the agent's response as `docs/protocol.md` section 4 defines it
for the timing class, on rows that have one; the median over those rows. The agent's speech is found by voice
activity detection on the recorded sound with words from local speech recognition (faster-whisper `small.en`).
95 % intervals from resampling the rows (2,000 draws).

| Agent (path) | TOR-Alignment, % | Median latency, ms (rows with a latency) |
|---|---|---|
| Bid-and-cancel Moshi (live) | 29.6 [16.7, 42.6] | 956 [0, 1,828] (17) |
| Bid-and-cancel Moshi, tokens hidden (live; the same model in other conversations) | 31.5 [20.4, 44.4] | 52 [0, 7,156] (17) |
| Untuned Moshi (live) | 48.1 [35.2, 61.1] | 748 [460, 1,828] (31) |
| Bid-and-cancel Moshi (offline replay, model time) | 27.8 [16.7, 40.7] | 716 [12, 2,836] (15) |
| Untuned Moshi (offline replay, model time) | 42.6 [29.6, 55.6] | 708 [108, 2,228] (24) |
| HeyGen LiveAvatar (live session) | 38.9 [25.9, 51.9] | 1,800 [1,224, 1,996] (28) |
| Anam (live session) | 44.4 [31.5, 57.4] | 2,092 [1,372, 4,348] (31) |
| Tavus CVI (live session) | 31.5 [20.4, 44.4] | 1,956 [1,716, 2,276] (26) |

Paired differences in TOR-Alignment over the 54 rows (percentage points, 95 % interval): live bid-and-cancel (29.6
%) minus live untuned (48.1 %): −18.5 [−31.5, −5.6]; live bid-and-cancel (29.6 %) minus offline bid-and-cancel
(27.8 %): +1.9 [−9.3, +13.0]; live untuned (48.1 %) minus offline untuned (42.6 %): +5.6 [−5.6, +16.7].

**Response gap** (`scripts/vrm_live_report.py`). Event: an utterance of the recorded user (voiced regions closer
than 0.64 s joined) that ends at least 2 s before the end of the clip. It counts as taken up when the agent is
silent at the user's last sound and the agent's next utterance starts within 2 s of it and before the user's next
utterance. Gap: the agent's first sound minus the user's last sound, both by voice activity detection, the agent's
on the recorded sound. Denominator of the share: all 318 such user utterance ends. Median with 95 % interval from
resampling the gaps, and the quartiles.

| Agent (path) | Taken up, of 318 user utterance ends | Gap, median, ms | Gap, quartiles, ms | Share of the clip time the agent speaks, % |
|---|---|---|---|---|
| Bid-and-cancel Moshi (live) | 42 (13.2 %) | 728 [552, 856] | 352 to 984 | 12.2 |
| Bid-and-cancel Moshi, tokens hidden (live) | 39 (12.3 %) | 616 [456, 776] | 376 to 824 | 11.4 |
| Untuned Moshi (live) | 72 (22.6 %) | 552 [520, 616] | 424 to 720 | 21.9 |
| Bid-and-cancel Moshi (offline replay, model time) | 38 (11.9 %) | 440 [200, 840] | 136 to 1,064 | 14.0 |
| Untuned Moshi (offline replay, model time) | 33 (10.4 %) | 232 [72, 424] | 40 to 552 | 25.3 |
| HeyGen LiveAvatar (live session) | 70 (22.0 %) | 1,800 [1,752, 1,832] | 1,672 to 1,864 | 44.5 |
| Anam (live session) | 11 (3.5 %) | 1,384 [264, 1,800] | 328 to 1,784 | 39.7 |
| Tavus CVI (live session) | 66 (20.8 %) | 1,768 [1,736, 1,848] | 1,704 to 1,896 | 27.5 |

The 2 s limit of the definition cuts into the commercial avatars' answers: HeyGen's and Tavus's gaps lie just
under it (quartiles 1,672 to 1,896 ms), so answers that came later are not counted, their medians are lower
bounds and their shares taken up are undercounts. Anam's median rests on 11 gaps.

1. **The timing result of the offline replay holds on the live path.** The fine-tuned model takes and leaves the
   floor as expected on 29.6 % of the timed rows against 48.1 % for the untuned model (−18.5 percentage points
   [−31.5, −5.6]; offline 27.8 % against 42.6 %). Hiding the tokens from the cue generator does not change the
   model's speech, and that run scores 31.5 %.
2. **Latency invariant: fine-tuning adds no delay to the audio path.** A model step takes 36.4 ms (median) with
   the fine-tuned weights against 33.3 ms without them, both under the 80 ms a step may take; 124 of 90,592 steps
   went over 80 ms against 125 of 90,408. The round trip and the receive buffer are the same in the three runs.
3. **How soon the model answers.** On the live path untuned Moshi answers a median of 552 ms [520, 616] after the
   user's last sound and the fine-tuned model 728 ms [552, 856] (616 ms [456, 776] in the tokens-hidden run); the
   intervals overlap. The fine-tuned model takes up fewer of the user's utterance ends (13 % against 23 %) and
   speaks about half as much (12 % of the clip time against 22 %). The commercial avatars' gaps are 1,384 to
   1,800 ms (lower bounds, see the table). On the benchmark's own latency the untuned model
   has a median of 748 ms on the live path, against 1,800 to 2,092 ms for the three commercial avatars; the
   fine-tuned model's median rests on 17 rows and its interval spans 0 to 1,828 ms.
4. **What the live path adds.** For untuned Moshi the median gap is 552 ms live against 232 ms in model time
   (different conversations). The live figure includes the network, the bot's output queue and the browser's
   receive buffer (median 142 ms).

### 12.3 What differs from the commercial avatars' recordings, and limits

- The page ran in headless Chrome; the commercial avatars' pages ran in a Chrome window with a virtual camera and
  microphone. Here the user's audio replaces the microphone inside the page and the recorder takes the canvas and
  the received audio track; sound output and screen capture are not in the path.
- Moshi takes no system prompt; the commercial avatars were given the benchmark's prompt.
- The clip starts when the bot reports ready, 3.0 to 4.9 s after the connect call. The model runs on silence during
  that time and may already be speaking when the clip starts.
- One session per clip and one seed of the model per run. The control run is a different conversation from the run
  with tokens.
- The GPU region was short of capacity on the evening of the runs; the runs started 5 to 12 minutes after they
  were asked for. This did not affect the sessions.
- No person watched the recordings; the judge measures whether a cue is readable, not whether it is natural.

### 12.4 Reproduce and raw data

From `dualplex/v0/server` (one bot per run; `--model base` for the untuned model, `--hide-tokens` for the control):

    DUALPLEX_MODAL_REGION=ap modal run modal_tokens.py::serve --model lead8-drop0-human-cancel --minutes 200 --url-file <run>/bot.url --sessions-dir <sessions>

From this repository:

    uv run python scripts/vrm_live_record.py <run> --bot-url-file <run>/bot.url --sessions-dir <sessions> --kinesics <pipecat-kinesics> --variant tokens --port 5181 --warmup 1 --headless
    uv run ovfdb score-cues <run>
    uv run python scripts/vrm_cues_second_judge.py <run>
    uv run ovfdb score-timing <run> --manifest manifest/nvidia_test.jsonl
    uv run python scripts/vrm_live_report.py --prepare <run>
    uv run python scripts/vrm_live_report.py

The recorder skips clips that already have a `run.json`, so an interrupted run continues with the same command.

Raw outputs per clip, under `runs_nv/vrm_live_*/<clip>/`: `agent.webm` (the recording as the browser wrote it),
`agent.mp4` and `agent.wav` (the same, cut to the clip plus 5 s), `client_cues.jsonl` (every cue message with its
arrival time at the page), `page.json` (the page's picture counts and WebRTC statistics), `server/` (the bot's
record of the session: both audio tracks, every model step with its token and times, every cue message, the page's
reports), `turn_cues.jsonl` (the cue messages in clip time), `run.json`, `lanes/face.npy`, `cues.json`,
`cues_seamless_v2.json`, `agent.words.json` and the timing files. Per run: `manifest.jsonl`, `live_meta.json`,
`live_shift.json`, `record.log`, `serve.log`, `cues_summary.json`, `timing_summary.json`. All figures of this
section: `runs/vrm_live_cues/report.json`. The bot's records are also in
`dualplex/v0/robot/out/sessions-live/` and on a Modal Volume of that repository.
