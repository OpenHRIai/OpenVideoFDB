# Cue signalling: findings to date, for publication

Status on 2026-11-30 (hold-out test added in section 3.6; first written 2026-11-23). This note collects what has been established with the cue judge of `docs/protocol.md`
section 11, what may be claimed from it, and what may not. Every figure is taken from
`results/cues_nvidia_generation.md` (the full tables and checks) and `results/av_offset_source.md` (audio-video
timing); where the two notes and this one differ, those notes are the record.

**Units and terms used throughout.**

- **AUC**: area under the receiver operating characteristic curve. Here it is the probability that the judge
  scores a randomly chosen true event of a party above a randomly chosen non-event of the same party. 0.5 means
  the face shows nothing a viewer could use; 1.0 is perfect. Brackets give the 95 % interval from resampling clips
  or conversations.
- **Bid**: the visible cue a party shows ahead of the first sound of its own utterance, whether or not the other
  party is still speaking.
- **Utterance**: voiced regions of one party closer together than 0.64 s.
- **Turn end**: the last sound of an utterance after which the other party speaks next within 2 s. **Pause**: the
  last sound of an utterance after which the same party resumes first within 2 s.
- **n**: number of true events / number of non-events.

## 1. Facts to keep straight

1. The cue judge is an OpenVideoFDB extension. It is not part of the VideoFDB paper's protocol.
2. The judge reads only the agent's output video, through a face tracker, and the two parties' audio to place the
   moments. It reads nothing from the agent's internal state. Any agent that returns a video with a face can be
   scored.
3. The judge is a set of small recurrent networks trained on people in conversation. It is deterministic and uses
   no language model.
4. The score compares a party with itself: its events against its own non-events. It does not reward a face for
   looking human in general.
5. Only the user's side of each clip comes from the NVIDIA VideoFDB test set (121 clips of about 57 s). The avatar
   recordings were made for this work on 2026-10-17 and 2026-10-18 by playing the recorded user to each live
   avatar service. Nothing from the NVIDIA dataset is redistributed.
6. The user in those clips is a recording and does not react to the avatar. The people used as the reference are
   the two persons of the same clips in their original live call (202 videos).
7. Three avatar services were recorded: HeyGen and Anam (receive the user's audio) and Tavus (receives audio and
   video). The note does not rank them.
8. Own-corpus figures come in two kinds. Those from selection conversations were used to choose the stopping
   point and network size and are therefore slightly optimistic. Those from hold-out conversations (section 3.6)
   were computed once, on 2026-11-30, after every choice was fixed. The hold-out conversations were not untouched
   before that: earlier networks with other inputs and event rules were scored on them on 2026-11-11 and
   2026-11-14. No choice about the present judges was made on them.
9. The judge has not been validated against human raters (section 5).

## 2. The measure in brief

| Question | True events | Non-events | Face window read by the judge |
|---|---|---|---|
| Bid before a long utterance | first sound of an utterance of at least 1 s | listening moments of the same clip at the same time since the party's last speech | 3 s ending 0.4 s before the first sound |
| Bid before a short utterance | first sound of an utterance under 1 s | the same | the same |
| Turn end against pause, before the stop | turn ends | pauses | 2 s ending 0.3 s before the last sound |
| Turn end against pause, in the silence | turn ends | pauses | 2 s ending 0.3 s after the last sound |
| Turn end against mid-turn | turn ends of utterances of at least 2.3 s | moments at least 2.3 s into an utterance, with at least 1 s still to come | 2 s ending 0.3 s before the last sound |

- **Inputs** (default judge, 21 columns at 10 frames per second): head angles and their change; gaze relative to
  the partner and its change; the angle between the gaze, or the head, and the partner; mouth opening; blinks.
- **Gaze** is the head angle plus the eye's angle in the head, asin(3.2 × iris offset), the factor fitted on the
  Columbia Gaze Data Set (56 people; median horizontal error 2.9 degrees). Vertical gaze has about a third of the
  horizontal sensitivity.
- **Training data.** Two judges were trained independently: one on CANDOR (608 training conversations, 144
  selection conversations) and one on Seamless Interaction (867 training conversations, 81 selection
  conversations). The default is the CANDOR judge.
- **Event rules are taken from people's behaviour**, measured without any model on every speech start of the
  training conversations (61,779 on Seamless Interaction, 377,134 on CANDOR): the 0.64 s that joins an utterance
  is where the share of starts preceded by a closed mouth passes one half (0.64 to 0.8 s on both corpora); the 2 s
  horizon is where someone has spoken after 95 to 97 % of stops and beyond which the next speaker is the same
  party in 51 % of cases. The 1 s boundary between long and short utterances is a convention; nothing in people's
  behaviour marks it.

## 3. Findings

### 3.1 The judge reads real cues on people it never saw

People in the NVIDIA clips (202 videos; neither judge was trained or selected on them):

| Question | n | Judge trained on CANDOR, AUC | Judge trained on Seamless Interaction, AUC |
|---|---|---|---|
| Bid before a long utterance | 238 / 231 | 0.73 [0.69, 0.77] | 0.74 [0.69, 0.79] |
| Bid before a short utterance | 188 / 190 | 0.64 [0.58, 0.70] | 0.61 [0.55, 0.66] |
| Turn end against pause, before the stop | 126 / 198 | 0.81 [0.75, 0.86] | 0.81 [0.76, 0.86] |
| Turn end against pause, in the silence | 114 / 202 | 0.81 [0.75, 0.86] | 0.81 [0.75, 0.87] |
| Turn end against mid-turn | 44 / 44 | 0.77 [0.68, 0.86] | 0.75 [0.65, 0.84] |

- The two judges agree within 0.04 AUC on every question.
- On the selection conversations of their own corpora the judges score 0.72 and 0.70 (bid before a long
  utterance), 0.63 and 0.64 (short), 0.70 and 0.72 (turn end against pause before the stop), 0.73 and 0.75 (in the
  silence), and 0.68 and 0.59 (turn end against mid-turn), CANDOR first.
- With the face of a different conversation in place of the party's own, people score 0.42 to 0.50 AUC on the bid
  and on turn end against pause: no score survives without the right face.

### 3.2 What the avatars' faces show (as recorded, judge trained on CANDOR)

| Question | People, AUC | HeyGen, AUC | Anam, AUC | Tavus, AUC |
|---|---|---|---|---|
| Bid before a long utterance | 0.73 [0.69, 0.77] | 0.56 [0.52, 0.61] (263 / 312) | 0.57 [0.52, 0.62] (197 / 227) | 0.55 [0.50, 0.60] (215 / 218) |
| Bid before a short utterance | 0.64 [0.58, 0.70] | 0.39 [0.30, 0.48] (38 / 43) | 0.65 [0.40, 0.87] (14 / 14) | 0.44 [0.27, 0.62] (23 / 23) |
| Turn end against pause, before the stop | 0.81 [0.75, 0.86] | 0.47 [0.37, 0.57] (133 / 59) | too few pauses (8) | too few pauses (16) |
| Turn end against pause, in the silence | 0.81 [0.75, 0.86] | 0.49 [0.40, 0.57] (137 / 59) | too few pauses (8) | too few pauses (16) |
| Turn end against mid-turn | 0.77 [0.68, 0.86] | 0.57 [0.49, 0.64] (89 / 89) | 0.57 [0.47, 0.68] (75 / 75) | 0.62 [0.54, 0.72] (50 / 50) |

1. **The avatars show the bid weakly.** People 0.73; the three avatars 0.55 to 0.57. The judge trained on Seamless
   Interaction gives 0.55 to 0.58.
2. **HeyGen's face does not show whether a stop is a turn end or a pause.** People 0.81; HeyGen 0.47 before the
   stop and 0.49 in the silence.
3. **Anam and Tavus almost never pause and resume in this setting** (8 and 16 pauses in 121 clips each), so the
   two pause questions cannot be scored for them.
4. **The avatars show a turn end against mid-turn slightly above chance** (0.57 to 0.62) and below people (0.77).
   The people's interval is wide (44 turn ends) and meets Tavus's.
5. **The avatars make few short utterances** (14 to 38 each), so the bid before a short utterance is not compared.

### 3.3 Which part of the face carries each cue

Loss of AUC when one group of inputs is exchanged between the moments of a question (judge trained on CANDOR):

| Question, party | AUC | Mouth | Head movement | Gaze direction and gaze on the partner |
|---|---|---|---|---|
| Bid before a long utterance, people | 0.73 | 0.140 | 0.024 | 0.033 |
| Bid before a long utterance, the three avatars | 0.55 to 0.57 | 0.031 to 0.048 | −0.005 to 0.016 | 0.000 to 0.007 |
| Turn end against pause before the stop, people | 0.81 | 0.095 | 0.019 | 0.093 |
| Turn end against pause in the silence, people | 0.81 | 0.055 | 0.010 | 0.108 |
| Turn end against pause before the stop, HeyGen | 0.50 | 0.038 | 0.022 | 0.003 |
| Turn end against mid-turn, people | 0.78 | 0.124 | 0.074 | 0.068 |
| Turn end against mid-turn, the three avatars | 0.57 to 0.62 | 0.011 to 0.046 | 0.022 to 0.058 | −0.003 to 0.009 |

- **The bid is read from the mouth**: the mouth opening ahead of the first sound, in people and avatars alike.
- **People's gaze distinguishes a turn end from a pause**; no avatar's gaze carries either end question.

### 3.4 How far ahead the bid shows

Bid before a long utterance, with the judge's window and that of the matched listening moment moved earlier
(judge trained on CANDOR, which was trained for the 0.4 s row, so earlier rows are lower bounds):

| Window ends this long before the first sound | People, AUC | HeyGen, AUC | Anam, AUC | Tavus, AUC |
|---|---|---|---|---|
| 0.4 s | 0.73 [0.69, 0.78] | 0.56 [0.52, 0.61] | 0.57 [0.52, 0.62] | 0.55 [0.50, 0.60] |
| 0.64 s | 0.66 [0.61, 0.70] | 0.50 [0.46, 0.55] | 0.52 [0.47, 0.57] | 0.50 [0.45, 0.54] |
| 1.0 s | 0.59 [0.54, 0.65] | 0.50 [0.46, 0.53] | 0.51 [0.47, 0.56] | 0.55 [0.50, 0.60] |
| 2.0 s | 0.58 [0.54, 0.63] | 0.54 [0.50, 0.58] | 0.53 [0.47, 0.58] | 0.49 [0.45, 0.54] |
| 3.0 s | 0.53 [0.47, 0.58] | 0.54 [0.50, 0.59] | 0.55 [0.51, 0.60] | 0.48 [0.44, 0.53] |

People's bid is readable up to 2 s before the first sound and is strongest in the last second. In the training
corpora the typical mouth is half open 0.47 s (Seamless Interaction) to 0.64 s (CANDOR) ahead.

### 3.5 Audio-video timing of the avatar recordings

- The recordings show, to within 31 to 40 ms, what a viewer in Chrome sees. The recording chain puts the picture
  early by a constant 31 ms (HeyGen), 32 ms (Anam) and 40 ms (Tavus); the rest of the measured lag is in the stream
  as Chrome plays it (363 stored recordings, 55 local control runs, 15 fresh vendor sessions).
- HeyGen's picture leads its sound by about 100 ms in every clip, because HeyGen does not send audio and video as
  one synchronised stream. Tavus's picture is late by 200 to 300 ms on some utterances, in Tavus's own stream (3
  measurable utterances in 5 sessions, on a different stock avatar). Anam's clip-to-clip spread is mostly noise of
  the lag estimator and receive-buffer excursions.
- **The as-recorded scores are therefore the finding.** Undoing the recording chain's constant changes the bid
  score from 0.56 to 0.53 (HeyGen), from 0.57 to 0.56 (Anam) and from 0.55 to 0.52 (Tavus), inside the intervals
  and never upward.
- Moving each clip so that mouth and sound coincide gives 0.52 [0.48, 0.57] (HeyGen), 0.63 [0.56, 0.70] (Anam)
  and 0.65 [0.60, 0.70] (Tavus) against the people's 0.72 [0.68, 0.77]. These describe the avatars with their
  audio-video lag removed, not as viewed. Anam's figure may be raised by the alignment itself, since its per-clip
  offsets are mostly estimator noise; that effect was not measured.

### 3.6 Hold-out test on the training corpora (run once, 2026-11-30)

Each judge on the hold-out conversations of its own corpus, which took no part in training or selection: 840
CANDOR conversations (1,679 participant videos; at most 25 moments per video and class, as in training) and 200
Seamless Interaction conversations (400 participant videos). The moments are labelled with the judge's own event
rules and scored with the judge files as published. Brackets: 95 % interval from resampling conversations (2,000
draws). **Control**: the same moments read from the face of a participant of another conversation of the same set.
**Selection**: the same judge on its selection conversations (144 CANDOR, 81 Seamless Interaction).

Default judge (21 columns: head, gaze, mouth opening, blinks):

| Question | CANDOR n | CANDOR hold-out, AUC | CANDOR selection, AUC | CANDOR control, AUC | Seamless n | Seamless hold-out, AUC | Seamless selection, AUC | Seamless control, AUC |
|---|---|---|---|---|---|---|---|---|
| Bid before a long utterance | 41,746 / 41,746 | 0.723 [0.717, 0.728] | 0.718 | 0.505 | 5,223 / 5,223 | 0.723 [0.707, 0.739] | 0.696 | 0.502 |
| Bid before a short utterance | 41,149 / 41,149 | 0.632 [0.627, 0.637] | 0.631 | 0.505 | 2,401 / 2,401 | 0.611 [0.594, 0.629] | 0.636 | 0.500 |
| Turn end against pause, before the stop | 41,809 / 38,312 | 0.706 [0.701, 0.711] | 0.700 | 0.501 | 4,530 / 2,533 | 0.755 [0.735, 0.776] | 0.723 | 0.513 |
| Turn end against pause, in the silence | 41,813 / 38,313 | 0.732 [0.727, 0.738] | 0.727 | 0.498 | 4,525 / 2,540 | 0.782 [0.763, 0.803] | 0.752 | 0.511 |
| Turn end against mid-turn | 40,754 / 40,779 | 0.683 [0.678, 0.688] | 0.683 | 0.498 | 1,704 / 1,699 | 0.652 [0.632, 0.674] | 0.592 | 0.488 |

Judges on inputs that bodies without a mouth or without eyes can show, hold-out AUC:

| Question | CANDOR, head and gaze (16 columns) | CANDOR, head only (8 columns) | Seamless, head and gaze | Seamless, head only |
|---|---|---|---|---|
| Bid before a long utterance | 0.664 [0.659, 0.669] | 0.648 [0.643, 0.653] | 0.666 [0.650, 0.682] | 0.626 [0.611, 0.642] |
| Bid before a short utterance | 0.590 [0.586, 0.595] | 0.588 [0.583, 0.593] | 0.582 [0.565, 0.599] | 0.569 [0.551, 0.586] |
| Turn end against pause, before the stop | 0.682 [0.677, 0.687] | 0.656 [0.650, 0.661] | 0.741 [0.722, 0.761] | 0.672 [0.650, 0.695] |
| Turn end against pause, in the silence | 0.706 [0.701, 0.712] | 0.679 [0.673, 0.684] | 0.768 [0.747, 0.789] | 0.691 [0.669, 0.713] |
| Turn end against mid-turn | 0.660 [0.656, 0.665] | 0.637 [0.632, 0.642] | 0.630 [0.607, 0.654] | 0.584 [0.564, 0.604] |

Controls of these four judges: 0.49 to 0.52.

- **The selection figures hold.** On CANDOR every hold-out AUC is within 0.006 of its selection value. On Seamless
  Interaction four questions score 0.027 to 0.060 higher on the hold-out than on the selection conversations and
  the bid before a short utterance 0.025 lower; the selection set there is small (81 conversations).
- **Without the right face nothing is scored**: controls 0.49 to 0.52 on every question and input set.
- **Head movement alone carries each cue in part**: the head-only judges score 0.57 to 0.69 against 0.61 to 0.78
  for the default judges. The mouth adds most on the bid (0.65 to 0.72 on CANDOR), gaze on the turn-end
  questions of Seamless Interaction (0.67 to 0.74 before the stop).
- Raw records: one row per scored moment (conversation, video, question, label, event time, each judge's
  probability, control flag) in `runs/{candor,r2}/cues/gru/rules2/holdout2/events.parquet` of the training
  repository (804,376 and 57,888 rows), with `summary.json`. Script: `scripts/cue_gru_holdout2.py` there; a marker
  file refuses a second run.

## 4. Two corrections made to the measure, and why

Both removed a shortcut by which a party's speech history, visible in the mouth, answered a question without the
cue the question is about.

1. **Bid: matched listening moments.** The judge's window reaches 3.4 s back, so the window of most bids holds the
   party's own earlier speech, and a party that spoke two seconds ago is likelier to speak again. Compared with any
   listening moment, people scored 0.80; compared with a listening moment at the same time since the party's last
   speech, 0.72 to 0.73.
2. **Turn end against mid-turn: full-speech windows.** Asked at every turn end, the window of a short utterance's
   end held the silence before the utterance. People then scored 0.84 [0.79, 0.89], of which the mouth carried
   0.207, and the avatars 0.40 to 0.52; where the party spoke throughout both windows, the same networks gave
   people 0.70 [0.61, 0.80]. Under the rule now in force, with the network retrained on it, people score 0.77
   [0.68, 0.86] and the avatars 0.57 to 0.62.

Turn end against pause was tested for the same effect and keeps its rule: people score 0.81 [0.75, 0.86] over all
moments, 0.77 [0.70, 0.84] where both utterances last at least 2.3 s (45 / 138) and 0.72 [0.62, 0.81] where both
are shorter (81 / 60).

Training the networks on the event rules they are asked with (version 2 judge files) raised the AUC on the
selection conversations from 0.691 to 0.718 (bid before a long utterance), 0.604 to 0.631 (short), 0.654 to 0.700
and 0.694 to 0.727 (turn end against pause before the stop and in the silence) and 0.664 to 0.683 (turn end
against mid-turn) on CANDOR; on Seamless Interaction from 0.666 to 0.696, 0.608 to 0.636, 0.678 to 0.723, 0.713 to
0.752 and 0.577 to 0.592.

## 5. What may not be claimed

- **No ranking of the avatars.** Their intervals overlap on every question, and the two judges order them
  differently.
- **Not that viewers perceive these cues.** The judge has not been validated against human raters: no study has
  asked people to watch the same moments and say whether a turn is about to begin or end. The judge shows that
  the information is in the face track; it does not show that viewers see it, nor that a higher score looks more
  natural or is preferred. A rater study (muted clips of the scored moments, people's and agents', with raters'
  judgements compared with the judge's probabilities) is the planned validation and has not been started.
- **Not a like-for-like comparison of people and avatars.** The people are in a live two-way call; the avatars
  answer a recording that cannot react to them.
- **Nothing about pauses for Anam and Tavus**, and nothing about short utterances for any avatar.
- **Nothing about bids that are not followed by speech.** Every bid here precedes an utterance.
- **Not that the hold-out conversations were untouched.** They were scored twice by earlier networks
  (2026-11-11, 2026-11-14) before the single scoring of the present judges (section 3.6).
- **Nothing about bodies without a face** the tracker finds, such as a robot without facial features.

## 6. Open before publication

1. Copy the notice text required by the CANDOR Corpus License 2.1 into the documentation of the judge file, and
   decide where the judge files are published. They are not in the repository.
2. Add the cue table to `ovfdb report`.
3. Done 2026-11-30: the hold-out test (section 3.6).
4. Unexplained: with another conversation's face, several scores are below 0.5 (people's bid 0.42 [0.36, 0.47],
   Anam 0.43, Tavus 0.44). The check has not been repeated for turn end against mid-turn under its final rule.
5. Optional: a small recording with user turns that draw long answers, to obtain pauses for Anam and Tavus.

## 7. Licences

- Default judge: trained on the CANDOR corpus (CANDOR Corpus License 2.1: training and commercial use permitted,
  redistribution of the recordings or derivatives of them not permitted, notice and link required with a shared
  model). The file holds no recordings.
- Second judge: trained on Seamless Interaction (CC BY-NC 4.0); non-commercial use.
- Gaze factor: fitted on the Columbia Gaze Data Set (non-commercial use).
- Clips: NVIDIA VideoFDB test set, under its own terms; processed locally and not redistributed.

## 8. Where things are

- Code: `ovfdb/score/cue_judge.py` (features, networks' forward pass, events, scoring), `ovfdb/score/av_timing.py`
  (recording-chain constants and timing warnings), `ovfdb score-cues`.
- Protocol: `docs/protocol.md` section 11.
- Full results and checks: `results/cues_nvidia_generation.md`. Audio-video timing: `results/av_offset_source.md`.
- Per-clip scores: `<run>/<clip>/cues.json` and `<run>/cues_summary.json` under `runs_nv/`; the people's under
  `runs/cues_people/nvidia_test/`.
- Judge files: `data/models/cue_judge_<corpus>_<inputs>_v2.npz` (not in the repository).
