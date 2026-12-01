# Cue signalling (OpenVideoFDB extension, docs/protocol.md section 11)

<!-- Written by ovfdb.score.report.cue_section from stored cues_summary.json files (2026-11-30). -->

Rows: the people of the 202 NVIDIA VideoFDB test clips; three commercial avatar services, each recorded on the 121
generation clips; and a VRM avatar (a 3D character in the VRM format, drawn by the pipecat-kinesics browser client)
rendered on the same 121 clips from recorded output of the Moshi speech model: with the cue tokens of the
fine-tuned model driving the face (`tokens`), with the same audio and the tokens ignored (`no-tokens`), and with
the audio of the model before fine-tuning. The VRM rows are renders of recorded model output, not recordings of
the live path.

Not part of the VideoFDB paper's protocol. Does the party's face show its turn-taking intentions? Each cell is the AUC (area under the receiver operating characteristic curve): the probability that the cue judge scores a randomly chosen true event of the party above a randomly chosen non-event of the same party, read from the party's video alone. 0.5 = the face shows nothing a viewer could use; 1.0 = perfect. Brackets: 95 % interval from resampling clips. Parentheses: number of true events / number of non-events; ⚠ = fewer than 20 of either, do not compare. Judge file: cue_judge_candor_avatar4_v2. The judge has not been validated against human raters.

- **Bid before a long utterance.** True events: the first sound of the party's utterances of at least 1 s. Non-events: moments at which the party is silent, starts no utterance in the next 1.5 s, and has the same time since its last speech (within 0.3 s). Window: 3 s of the face track ending 0.4 s before the moment.
- **Bid before a short utterance.** As the bid before a long utterance, for the party's utterances shorter than 1 s.
- **Turn end against pause, before the stop.** True events: ends of the party's utterances after which the other party speaks next, within 2 s. Non-events: ends after which the same party resumes first, within 2 s. Window: 2 s of the face track ending 0.3 s before the last sound.
- **Turn end against pause, in the silence.** The same events and non-events as before the stop. Window: 2 s of the face track ending 0.3 s after the last sound.
- **Turn end against mid-turn.** True events: the turn ends of the party's utterances of at least 2.3 s. Non-events: moments at least 2.3 s into the party's own utterances with at least 1 s of speech still to come. Window: 2 s of the face track ending 0.3 s before the moment.

| Party | Run | Clips | Bid before a long utterance | Bid before a short utterance | Turn end against pause, before the stop | Turn end against pause, in the silence | Turn end against mid-turn |
|---|---|---|---|---|---|---|---|
| People of the clips (human reference) | `nvidia_test` | 202 | 0.73 [0.69, 0.77] (238 / 231) | 0.64 [0.58, 0.70] (188 / 190) | 0.81 [0.75, 0.86] (126 / 198) | 0.81 [0.75, 0.86] (114 / 202) | 0.77 [0.68, 0.86] (44 / 44) |
| HeyGen LiveAvatar, cascaded (Helen, gpt-5.4-nano) | `heygen_a2av` | 121 | 0.56 [0.52, 0.61] (263 / 312) | 0.39 [0.30, 0.48] (38 / 43) | 0.47 [0.37, 0.57] (133 / 59) | 0.49 [0.40, 0.57] (137 / 59) | 0.57 [0.49, 0.64] (89 / 89) |
| Anam, cascaded (Cara-4, Gemini 3 Flash) | `anam_a2av` | 121 | 0.57 [0.52, 0.62] (197 / 227) | 0.65 [0.40, 0.87] (14 / 14) ⚠ | 0.61 [0.39, 0.81] (98 / 8) ⚠ | 0.83 [0.62, 0.97] (98 / 8) ⚠ | 0.57 [0.47, 0.68] (75 / 75) |
| Tavus CVI, cascaded (Phoenix-4.5, tavus-gemma-4) | `tavus_av2av` | 121 | 0.55 [0.50, 0.60] (215 / 218) | 0.44 [0.27, 0.62] (23 / 23) | 0.50 [0.33, 0.66] (74 / 16) ⚠ | 0.40 [0.25, 0.55] (74 / 16) ⚠ | 0.62 [0.54, 0.72] (50 / 50) |
| VRM avatar `avatar`, cue mode `tokens`, on the audio of `moshi_human_cancel_a2a` | `vrm_avatar_moshi_bidcancel_max04_eyes_tokens` | 121 | 0.78 [0.74, 0.82] (238 / 223) | 0.90 [0.86, 0.94] (139 / 132) | 0.50 [0.42, 0.58] (227 / 66) | 0.53 [0.46, 0.61] (260 / 66) | 0.50 [0.37, 0.62] (21 / 21) |
| VRM avatar `avatar`, cue mode `no-tokens`, on the audio of `moshi_human_cancel_a2a` | `vrm_avatar_moshi_bidcancel_max04_eyes_notokens` | 121 | 0.53 [0.49, 0.56] (238 / 223) | 0.53 [0.47, 0.59] (139 / 132) | 0.45 [0.36, 0.53] (227 / 66) | 0.50 [0.43, 0.57] (260 / 66) | 0.41 [0.24, 0.57] (21 / 21) |
| VRM avatar `avatar`, cue mode `tokens`, on the audio of `moshi_base_a2a` | `vrm_avatar_moshi_base_max04_eyes` | 121 | 0.52 [0.49, 0.55] (407 / 374) | 0.53 [0.49, 0.57] (241 / 227) | 0.64 [0.57, 0.71] (331 / 122) | 0.61 [0.55, 0.66] (371 / 122) | 0.53 [0.36, 0.67] (46 / 46) |

## How often each question arises

Scored true events / non-events per 10 minutes of the party's video (the counts of the table above divided by the minutes of video scored, times 10). Minutes and not clips, because a clip is not the same unit for every party: for an agent it is one recording of the agent answering one benchmark clip; for the people it is one person on video in one benchmark clip, and a clip with both people on video counts twice. A party that seldom produces one kind of event, for example an agent that rarely pauses within its turn or rarely gives an utterance shorter than 1 s, has a low rate here and a cell marked ⚠ above (fewer than 20 of either kind in the whole run): for that party the question hardly arises, and the low rate, compared with the rate of the people of the clips, is the result to report in place of the AUC.

| Party | Run | Clips | Video, minutes | Bid before a long utterance | Bid before a short utterance | Turn end against pause, before the stop | Turn end against pause, in the silence | Turn end against mid-turn |
|---|---|---|---|---|---|---|---|---|
| People of the clips (human reference) | `nvidia_test` | 202 | 170.2 | 14.0 / 13.6 | 11.0 / 11.2 | 7.4 / 11.6 | 6.7 / 11.9 | 2.6 / 2.6 |
| HeyGen LiveAvatar, cascaded (Helen, gpt-5.4-nano) | `heygen_a2av` | 121 | 114.8 | 22.9 / 27.2 | 3.3 / 3.7 | 11.6 / 5.1 | 11.9 / 5.1 | 7.8 / 7.8 |
| Anam, cascaded (Cara-4, Gemini 3 Flash) | `anam_a2av` | 121 | 114.1 | 17.3 / 19.9 | 1.2 / 1.2 ⚠ | 8.6 / 0.7 ⚠ | 8.6 / 0.7 ⚠ | 6.6 / 6.6 |
| Tavus CVI, cascaded (Phoenix-4.5, tavus-gemma-4) | `tavus_av2av` | 121 | 114.8 | 18.7 / 19.0 | 2.0 / 2.0 | 6.4 / 1.4 ⚠ | 6.4 / 1.4 ⚠ | 4.4 / 4.4 |
| VRM avatar `avatar`, cue mode `tokens`, on the audio of `moshi_human_cancel_a2a` | `vrm_avatar_moshi_bidcancel_max04_eyes_tokens` | 121 | 114.9 | 20.7 / 19.4 | 12.1 / 11.5 | 19.8 / 5.7 | 22.6 / 5.7 | 1.8 / 1.8 |
| VRM avatar `avatar`, cue mode `no-tokens`, on the audio of `moshi_human_cancel_a2a` | `vrm_avatar_moshi_bidcancel_max04_eyes_notokens` | 121 | 114.9 | 20.7 / 19.4 | 12.1 / 11.5 | 19.8 / 5.7 | 22.6 / 5.7 | 1.8 / 1.8 |
| VRM avatar `avatar`, cue mode `tokens`, on the audio of `moshi_base_a2a` | `vrm_avatar_moshi_base_max04_eyes` | 121 | 114.9 | 35.4 / 32.6 | 21.0 / 19.8 | 28.8 / 10.6 | 32.3 / 10.6 | 4.0 / 4.0 |
