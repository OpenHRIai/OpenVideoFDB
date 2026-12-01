# Cue signalling on the NVIDIA test clips: three avatars and the people in the same clips

A summary of the findings for publication is in `results/cue_judge_findings.md`.

This note reports the cue-signalling measure of `docs/protocol.md` §11, an OpenVideoFDB extension that is not part
of the VideoFDB paper's protocol. It asks whether a party's face shows its bid (that it is about to speak) and
whether it shows that a turn is ending.

**Units.** AUC = area under the receiver operating characteristic curve: the probability that the judge scores a
random true event of a party above a random non-event of the same party (0.5 = the face shows nothing; 1.0 =
perfect). Brackets: 95 % interval from resampling clips (500 draws). Times in seconds or milliseconds as stated.
n = true events / non-events.

**Data.** 121 clips of the NVIDIA VideoFDB test set (about 57 s each; the user is a recorded person on a video
call). Agents: the recordings of `runs_nv/heygen_a2av`, `runs_nv/anam_a2av` (both receive the user's audio only)
and `runs_nv/tavus_av2av` (receives audio and video), made on 2026-10-17. People: the 202 videos of the persons in
the same clips, each scored exactly as an agent is. Neither judge saw these people in training.

**Events.** Voiced regions of one party closer than 0.64 s are one utterance; a bid precedes the first sound of an
utterance (long: at least 1 s; short: under 1 s); at an utterance's last sound it is a turn end if the other party
speaks next and a pause if the same party resumes first, when someone speaks within 2 s. The values 0.64 s and 2 s
are taken from people's behaviour on Seamless Interaction and CANDOR, and 1 s is a convention (§11 of the protocol). Each bid is compared with a listening moment
of the same clip at the same time since the party's last speech (§11 of the protocol gives the reason). Turn end
against mid-turn is asked only where the party's utterance began at least 2.3 s before the moment, so that the
party speaks throughout the judge's window (§6a gives the reason).

**Reproduce.** `ovfdb score-cues runs_nv/<run> --manifest manifest/nvidia_test.jsonl` and
`ovfdb score-cues --people manifest/nvidia_test.jsonl`, default judge `cue_judge_candor_avatar4_v2.npz`.

**Judge versions.** Version 2 judge files (`*_v2.npz`, 2026-11-23) hold networks trained on moments labelled with
the event rules above, with a separate network for the bid before a short utterance. Version 1 files hold networks
trained with the corpora's own event rules and asked the questions above. Every section uses version 2; section 2a compares the versions.

## 1. Main result (version 2 judge trained on CANDOR; as recorded)

| Question | People (202 videos) | HeyGen | Anam | Tavus |
|---|---|---|---|---|
| Bid before a long utterance | 0.73 [0.69, 0.77] (238 / 231) | 0.56 [0.52, 0.61] (263 / 312) | 0.57 [0.52, 0.62] (197 / 227) | 0.55 [0.50, 0.60] (215 / 218) |
| Bid before a short utterance | 0.65 [0.58, 0.70] (188 / 190) | 0.39 [0.30, 0.48] (38 / 43) | 0.65 [0.40, 0.87] (14 / 14) | 0.44 [0.27, 0.62] (23 / 23) |
| Turn end against pause, 0.3 s before the stop | 0.81 [0.75, 0.86] (126 / 198) | 0.47 [0.37, 0.57] (133 / 59) | too few pauses (8) | too few pauses (16) |
| Turn end against pause, 0.3 s into the silence | 0.81 [0.75, 0.86] (114 / 202) | 0.49 [0.40, 0.57] (137 / 59) | too few pauses (8) | too few pauses (16) |
| Turn end against mid-turn | 0.77 [0.68, 0.86] (44 / 44) | 0.57 [0.49, 0.64] (89 / 89) | 0.57 [0.47, 0.68] (75 / 75) | 0.62 [0.54, 0.72] (50 / 50) |

For scale, on held-aside people of its own training corpus (the selection conversations, same event rules) the
judge scores 0.72 on the bid before a long utterance, 0.63 before a short one, 0.70 and 0.73 on turn end against
pause before and after the stop, and 0.68 on turn end against mid-turn. These figures are like for like with the
table. They are the best of the configurations tried on those conversations, so they are slightly optimistic.

What the table supports:

1. **People's faces show the bid before a long utterance; the avatars' faces show it weakly as recorded.** People
   0.73, the avatars 0.55 to 0.57. This finding depends on audio-video timing: see §4.
2. **People's faces show whether a stop is a turn end or a pause; HeyGen's does not.** People 0.81 before the stop
   and in the silence; HeyGen 0.47 and 0.49. Anam and Tavus make too few pauses in these clips (8 and 16) to be
   scored on these two questions.
3. **Short utterances are announced less.** People 0.65. The avatars make too few short utterances for a firm
   comparison (14 to 38 per avatar).
4. **People's faces show a turn end against mid-turn more clearly than the avatars' do, on few moments.** People
   0.77, the avatars 0.57 to 0.62. Only 44 of the people's 126 turn ends follow an utterance of at least 2.3 s, so
   the people's interval is wide (0.68 to 0.86) and meets Tavus's (0.54 to 0.72).

## 2. The second judge (version 2, trained on Seamless Interaction)

| Question | People | HeyGen | Anam | Tavus |
|---|---|---|---|---|
| Bid before a long utterance | 0.74 [0.69, 0.79] | 0.56 [0.51, 0.61] | 0.55 [0.49, 0.61] | 0.58 [0.52, 0.63] |
| Bid before a short utterance | 0.61 [0.55, 0.66] | 0.51 [0.41, 0.60] | 0.57 [0.39, 0.76] | 0.55 [0.37, 0.73] |
| Turn end against pause, 0.3 s before the stop | 0.81 [0.76, 0.86] | 0.46 [0.37, 0.56] | too few pauses (8) | too few pauses (16) |
| Turn end against pause, 0.3 s into the silence | 0.81 [0.75, 0.87] | 0.48 [0.40, 0.56] | too few pauses (8) | too few pauses (16) |
| Turn end against mid-turn | 0.75 [0.65, 0.84] | 0.59 [0.51, 0.67] | 0.57 [0.49, 0.66] | 0.62 [0.52, 0.71] |

On its own corpus this judge scores 0.70, 0.64, 0.72, 0.75 and 0.59 on the five questions in the order of the
table. The findings hold under both judges, and the two judges now agree on the people for every question
(largest difference 0.04). The order among the avatars still differs between judges; this note does not rank them.

## 2a. Version 1 against version 2

AUC on each corpus's selection conversations labelled with the event rules above (default input set of 21
columns; CANDOR 6,612 to 7,175 moments per class, Seamless Interaction 780 to 2,292):

| Question | CANDOR, version 1 | CANDOR, version 2 | Seamless, version 1 | Seamless, version 2 |
|---|---|---|---|---|
| Bid before a long utterance | 0.691 | 0.718 | 0.666 | 0.696 |
| Bid before a short utterance | 0.604 | 0.631 | 0.608 | 0.636 |
| Turn end against pause, 0.3 s before the stop | 0.654 | 0.700 | 0.678 | 0.723 |
| Turn end against pause, 0.3 s into the silence | 0.694 | 0.727 | 0.713 | 0.752 |
| Turn end against mid-turn | 0.664 | 0.683 | 0.577 | 0.592 |

Training on the rules the judge is asked with adds 0.03 to 0.05 on the bid and on turn end against pause, and
0.02 on turn end against mid-turn.

On the people of the NVIDIA clips (CANDOR judge, version 1 then version 2): bid before a long utterance 0.72 and
0.73, before a short one 0.61 and 0.65, turn end against pause 0.76 and 0.81 before the stop and 0.78 and 0.81 in
the silence, turn end against mid-turn 0.66 (version 1, moments of any utterance length) and 0.77 (version 2, utterances of
at least 2.3 s). Version 1 scores of every clip are kept beside the new ones
(`cues_v1.json`, `cues_summary_v1.json`).

## 3. How far ahead the bid shows

The judge reads 3 s of face. Each row moves that window, and the window of the matched listening moment, earlier
(CANDOR judge).

| Window ends this long before the first sound | People | HeyGen | Anam | Tavus |
|---|---|---|---|---|
| 0.4 s (as trained) | 0.73 [0.69, 0.78] | 0.56 [0.52, 0.61] | 0.57 [0.52, 0.62] | 0.55 [0.50, 0.60] |
| 0.64 s | 0.66 [0.61, 0.70] | 0.50 [0.46, 0.55] | 0.52 [0.47, 0.57] | 0.50 [0.45, 0.54] |
| 1.0 s | 0.59 [0.54, 0.65] | 0.50 [0.46, 0.53] | 0.51 [0.47, 0.56] | 0.55 [0.50, 0.60] |
| 1.5 s | 0.59 [0.53, 0.63] | 0.55 [0.51, 0.59] | 0.53 [0.48, 0.59] | 0.49 [0.44, 0.53] |
| 2.0 s | 0.58 [0.54, 0.63] | 0.54 [0.50, 0.58] | 0.53 [0.47, 0.58] | 0.49 [0.45, 0.54] |
| 3.0 s | 0.53 [0.47, 0.58] | 0.54 [0.50, 0.59] | 0.55 [0.51, 0.60] | 0.48 [0.44, 0.53] |

People's bid is readable up to 2 s before the first sound and is strongest in the last second. The judge was
trained for the 0.4 s row, so the earlier rows are lower bounds.

## 4. Face tracking and audio-video timing

| Party | Clips | Frames with a face, median (worst clip) | Head-turn spread within a clip, degrees | Iris-offset spread, eye widths | Video behind audio, median [quartiles], ms |
|---|---|---|---|---|---|
| People | 202 | 100 % (98.4 %) | 1.9 | 0.028 | +8 [−16, +30] |
| HeyGen | 121 | 100 % (100 %) | 1.4 | 0.018 | −72 [−92, −21] |
| Anam | 121 | 100 % (100 %) | 1.1 | 0.010 | −56 [−338, +55] |
| Tavus | 121 | 100 % (90.6 %) | 0.7 | 0.007 | +190 [−81, +459] |

The last column is the lag of the mouth-opening track behind the party's own sound, from the peak of their
cross-correlation within 1 s either way (clips with a peak correlation of at least 0.3). People's video and audio
agree within about 25 ms. HeyGen's video leads its audio by about 70 ms in every clip. For Anam and Tavus the
offset differs between clips by several hundred milliseconds. **Determined on 2026-11-23
(`results/av_offset_source.md`): the offset is in the stream as Chrome plays it.** The recording chain accounts for
31 ms (HeyGen), 32 ms (Anam) and 40 ms (Tavus) of picture lead, constant per vendor; the production recorder was
within 13 to 20 ms of what Chrome displayed in 15 fresh sessions. HeyGen's lead is real for a viewer (HeyGen does
not send audio and video as one synchronised stream and Chrome plays the audio about 89 ms later than the picture).
Tavus's late picture is in its stream. Anam's clip-to-clip spread is mostly estimator noise and receive-buffer
excursions.

Scores after moving each clip's questions by its own measured offset:

| Question, judge | People | HeyGen | Anam | Tavus |
|---|---|---|---|---|
| Bid before a long utterance, CANDOR judge | 0.72 [0.68, 0.77] | 0.52 [0.48, 0.57] | 0.63 [0.56, 0.70] | 0.65 [0.60, 0.70] |
| Bid before a long utterance, Seamless judge | 0.74 [0.69, 0.78] | 0.54 [0.49, 0.59] | 0.61 [0.54, 0.69] | 0.67 [0.62, 0.72] |
| Turn end against pause, 0.3 s before the stop, CANDOR judge | 0.81 [0.76, 0.86] | 0.45 [0.36, 0.57] | too few pauses | too few pauses |

**The as-recorded bid scores are the finding; the corrected ones are the avatars with their lag removed.** As recorded they score 0.57 and 0.55; with each
clip's audio and video brought into step they score 0.63 and 0.65, below the people's 0.72 with intervals that
meet the people's at the edge. The offsets are in the vendors' streams as Chrome plays them (see above), so a viewer sees the weaker,
as-recorded cue: the as-recorded scores are the finding, and the corrected scores describe the avatars with their
audio-video lag removed. HeyGen is below people either way. The main table is as recorded. Undoing only the
recording chain's constant changes the bid score from 0.56 to 0.53 (HeyGen), 0.57 to 0.56 (Anam) and 0.55 to 0.52
(Tavus), inside the intervals (`results/av_offset_source.md` section 9).

Sections 4 to 6a place events with the voice-activity output stored beside the face tracks, which differs
slightly from the run's own (for example 145 turn ends for HeyGen against 133 in §1); the scores agree within 0.03.

## 5. Checks

| Check (CANDOR judge) | People | HeyGen | Anam | Tavus |
|---|---|---|---|---|
| Bid, the face of another conversation of the same party kind | 0.42 [0.36, 0.47] | 0.54 [0.47, 0.61] | 0.43 [0.35, 0.50] | 0.44 [0.37, 0.51] |
| Turn end against pause before the stop, the face of another conversation | 0.42 [0.31, 0.53] | 0.50 [0.38, 0.62] | too few | too few |
| Bid, both moments asked 2 s early | 0.59 [0.54, 0.63] | 0.50 [0.46, 0.53] | 0.54 [0.48, 0.59] | 0.50 [0.45, 0.55] |
| Turn end against pause before the stop, asked 2 s early | 0.72 [0.65, 0.78] | 0.53 [0.41, 0.66] | too few | too few |

- With another conversation's face no score is above chance (turn end against mid-turn was not repeated under its
  final rule). Several are below it (people's bid 0.42, Anam 0.43,
  Tavus 0.44); the cause was not determined.
- An earlier form of this check took the next video in the list, which for 30 of the 202 people is the partner in
  the same conversation, whose mouth moves when this party is silent. The table uses a face from a different conversation.
- Asked 2 s early, people's turn end against pause is still 0.72: what separates a turn end from a pause is present
  well before the stop.
- The feature code of `ovfdb/score/cue_judge.py` gives the training repository's probabilities to four decimal
  places on 803 questions of these clips (checked with the version 1 files; the code is unchanged).

## 6. What carries each decision (CANDOR judge)

Each group of inputs was exchanged between the moments of a question (20 repetitions), the others left as they
were. The table gives the AUC lost.

| Question, party | AUC | Mouth | Head movement | Gaze direction and gaze on the partner | Blinks, gaze movement, head on the partner |
|---|---|---|---|---|---|
| Bid before a long utterance, people | 0.73 | 0.140 | 0.024 | 0.033 | under 0.01 each |
| Bid before a long utterance, HeyGen | 0.56 | 0.042 | 0.016 | 0.007 | under 0.01 each |
| Bid before a long utterance, Anam | 0.57 | 0.048 | −0.005 | 0.000 | blinks −0.021 |
| Bid before a long utterance, Tavus | 0.55 | 0.031 | 0.009 | 0.001 | blinks 0.030 |
| Bid before a short utterance, people | 0.65 | 0.094 | 0.023 | 0.001 | blinks 0.017 |
| Turn end against pause before the stop, people | 0.81 | 0.095 | 0.019 | 0.093 | under 0.01 each |
| Turn end against pause in the silence, people | 0.81 | 0.055 | 0.010 | 0.108 | blinks 0.021 |
| Turn end against pause before the stop, HeyGen | 0.50 | 0.038 | 0.022 | 0.003 | under 0.01 each |
| Turn end against mid-turn, people | 0.78 | 0.124 | 0.074 | 0.068 | blinks 0.020 |
| Turn end against mid-turn, HeyGen | 0.57 | 0.011 | 0.023 | 0.009 | under 0.01 each |
| Turn end against mid-turn, Anam | 0.58 | 0.046 | 0.022 | −0.003 | blinks 0.027 |
| Turn end against mid-turn, Tavus | 0.62 | 0.035 | 0.058 | −0.001 | under 0.01 each |

- **The bid is read from the mouth**, for people and avatars alike: the mouth opening ahead of the first sound.
- **A turn end against a pause is read from gaze and from the mouth**, in people. With version 1 it was gaze alone
  (0.115, mouth −0.009); the version 2 network also uses the mouth (0.095). No avatar's gaze carries it.
- **Turn end against mid-turn is read from the mouth, head movement and gaze together** in people (44 turn ends),
  and from the mouth and head movement in the avatars; no avatar's gaze carries it.

## 6a. Why turn end against mid-turn is asked only where the party speaks throughout the window

The question was first asked at every turn end, against moments from 0.5 s into an utterance. The 2 s window of a
turn end then begins before the utterance when the utterance is short, and the mouth tells the two apart without
any end cue. Under that rule (networks trained on it):

| Party | Time into the utterance, turn ends (median, s) | Time into the utterance, mid-turn moments (median, s) | All moments | The party speaks throughout both windows |
|---|---|---|---|---|
| People | 0.8 | 6.5 | 0.84 [0.79, 0.89] (126 / 102) | 0.70 [0.61, 0.80] (45 / 82) |
| HeyGen | 4.0 | 2.1 | 0.49 [0.43, 0.56] (145 / 148) | 0.55 [0.45, 0.65] (95 / 72) |
| Anam | 5.4 | 3.2 | 0.40 [0.33, 0.49] (92 / 90) | 0.52 [0.42, 0.63] (72 / 54) |
| Tavus | 5.6 | 3.4 | 0.52 [0.42, 0.63] (78 / 78) | 0.56 [0.45, 0.66] (55 / 49) |

In these clips the people's turn-ending utterances are short and the avatars' are long, so the shortcut raised the
people's score and lowered the avatars'; the mouth carried 0.207 of the people's AUC. The rule now in force (§1)
asks only at turn ends of utterances of at least 2.3 s, against mid-turn moments at least 2.3 s into an utterance
with at least 1 s still to come, and the network was retrained on such moments.

**Turn end against pause is affected little.** People's utterances are short before turn ends (median 0.8 s) and
long before pauses (5.2 s). Split by utterance length, 0.3 s before the stop: all moments 0.81 [0.75, 0.86]; both
utterances of at least 2.3 s 0.77 [0.70, 0.84] (45 / 138); both shorter 0.72 [0.62, 0.81] (81 / 60). HeyGen is 0.50
to 0.54 in every split. That rule is unchanged.

## 7. Limits

- The user is a recording, and the agent answers it; the people are in a live two-way call. The party kinds differ
  in more than the face.
- Turn end against mid-turn rests on 44 turn ends for people in these clips.
- Bids that are not followed by speech are not measured: every bid here precedes an utterance.
- Vertical gaze is weak in the tracker (about a third of the horizontal sensitivity).
- No study with human raters has yet confirmed that viewers see what the judge reads.

## 8. Licences

The default judge was trained on the CANDOR corpus (CANDOR Corpus License 2.1). The second judge was trained on
Seamless Interaction (CC BY-NC 4.0) and is for non-commercial use. The gaze factor was fitted on the Columbia Gaze
Data Set (non-commercial use). The clips are from the NVIDIA VideoFDB test set under its own terms.
