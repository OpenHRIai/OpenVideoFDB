# STATUS — shared progress board

Update this file at the start (claim) and end (report) of every session.
Keep entries terse. Dates are absolute (YYYY-MM-DD).

## Releases to the public repository
The public repository (remote `openhri`, branch `main`) receives releases only. A release is one squashed commit
on the local branch `public`, which holds exactly what is public:

1. On the working branch: all tests pass, and the difference `git diff public..<working branch>` has been read as
   an outside reader would read it (no keys, account names, local paths, or identifiers of other systems).
2. `git switch public && git merge --squash <working branch> && git commit`, with a message for outside readers.
3. `git push openhri public:main`.
4. `git switch <working branch> && git merge public`, so the next release starts from a shared point.

- 2026-12-01 — cue signalling (judge code, report, protocol section 11, results, model cards, channel map for
  bodies without a face).
- 2026-12-01 — body reader (`ovfdb/score/body_reader.py`, `scripts/body_reader.py`, `scripts/fetch_g1_model.sh`, two
  stored camera calibrations, `robot` extra, `tests/test_body_reader.py`). Ported from the prototype of the robot
  work; in one environment the port and the prototype give identical readings on a whole clip, and the known-pose
  check gives the figures reported before (0.991 and 1.012 degrees read per degree drawn).

## Contract changes
_Record any edit to `ovfdb/schema.py` or `ovfdb/harness/base.py` here so other sessions rebase._
- 2026-10-15 — initial schema (WS0).
- 2026-10-16 — `schema.py`: added `run_dir_names(samples)` — run dir = `<clip_id>`, or `<clip_id>__<bucket>` when
  the rows of one clip_id differ in `user_audio_path` (NVIDIA dual-bucket clips swap user/partner between buckets;
  the shared-dir layout silently fed the wrong channel). Used by `harness/streamer.run_manifest` and
  `score/pipeline.iter_rows`; `report` is unaffected (it reads clip_id from timing.json).
- 2026-11-30 — `schema.py`: added `CueQuestion` and `CUE_QUESTIONS`, the five cue-signalling questions of
  docs/protocol.md section 11 (bid before a long and a short utterance; turn end against pause before the stop and
  in the silence; turn end against mid-turn). Additive: nothing existing changed, and the paper's `Axis` list is
  untouched. Each member's value is the question's key under `tasks` in `cues_summary.json`, with `.label` and
  `.definition`. A cue question is scored as an AUC (area under the receiver operating characteristic curve) over
  a run, not as a 1-5 rating per clip, which is why it is not an `Axis`. Used by `score/report.py` (WS10).
- 2026-10-15 — `harness/base.py`: `AudioOut` gained `flush: bool = False` (barge-in: drop queued-unplayed audio at `t_received`; maps Gemini `server_content.interrupted`). Providers stamp `t_received` on their own clock (t=0 at first `push_audio`); streamer re-stamps on drain, keeps provider value as `t_agent` in events. (WS3)

## 2026-11-30 — WS10 judge completion for publication: claimed (side session)
- Scope: hold-out test of the version 2 judges (both corpora; 21-column, head-and-gaze and head-only input sets),
  cue questions as benchmark dimensions in `ovfdb/schema.py` and the report table, release folder for the two judges,
  `results/cue_judge_findings.md` updated. Human validation (plan phase 4) is not done and is stated as a limitation
  (maintainer decision 2026-11-30).
- Not touched here: `results/vrm_moshi_cues.md` (live-path scoring session) and `dualplex/v0/robot` (robot session).
- **Hold-out test done 2026-11-30, once** (maintainer's go-ahead the same day; laptop, no Modal). Version 2 judges on
  their own corpus's hold-out, default 21-column judge, AUC with 95 % interval over conversations: CANDOR (840
  conversations) bid before a long utterance 0.723 [0.717, 0.728], short 0.632, turn end against pause 0.706 before
  the stop and 0.732 in the silence, turn end against mid-turn 0.683; Seamless Interaction (200 conversations) 0.723
  [0.707, 0.739], 0.611, 0.755, 0.782, 0.652. Control (another conversation's face) 0.49 to 0.52. Head-and-gaze and
  head-only judges in `results/cue_judge_findings.md` section 3.6. Raw per-moment records and the script
  (`scripts/cue_gru_holdout2.py`, marker file) are in `smart-turn-multimodal-private` under
  `runs/{candor,r2}/cues/gru/rules2/holdout2/`. **Correction:** these conversations had been scored twice before by
  earlier networks (2026-11-11, 2026-11-14); the findings note no longer calls them unread.
- **Release folders prepared, nothing published:** `release/cue-judge-{candor,seamless}/` (model cards, judge files
  rebuilt by `scripts/cue_judge_release.py` with licence text and hold-out results in the metadata, weights checked
  unchanged, checksums). The CANDOR Corpus License is now version 2.2 (effective 2026-11-23).
- **Report:** `ovfdb/score/report.py` gained a "Cue signalling" part (`cue_rows`, `cue_markdown`, `cue_section`;
  `write(cue_dirs=...)`), active since the cue questions entered `ovfdb/schema.py` (see "Contract changes"; agreed
  by the maintainer 2026-11-30). `ovfdb report` writes the part for every run that has a `cues_summary.json`;
  `--cues <folder>` adds folders for this part only (the people of the clips). Table for people, the three
  commercial avatars and the VRM avatar: `results/cue_dimensions.md` (+ `cue_dimensions_cues.csv`), from stored
  scores, default judge. The VRM rows there are renders of recorded model output, not recordings of the live path.
  Tests: 239 pass.
- **Thin cue cells: decision (maintainer, 2026-11-30).** Three cells have fewer than 20 events of one kind on the
  121 generation rows (Anam: short utterances and pauses; Tavus: pauses). The comparison stays on the same 121 rows
  for every avatar; no further rows are recorded, because recording only some services on the perception rows would
  put their figures on different material. The scarcity is reported instead: `results/cue_dimensions.md` has a second
  table, "How often each question arises", with scored events per 10 minutes of video (per minute, because a
  "clip" is one agent recording for an agent and one person on video for the people). A queued recording of Anam and
  Tavus on the 105 perception rows was cancelled before any session started: nothing recorded, nothing billed.
  `scripts/run_avatar_extra_rows.py` (key-rotating recorder for further rows) is kept, unused.
- **People row is not matched to the agents' user.** It holds all 202 people on video in the 172 test clips, both
  roles and both buckets. The human partner answering the same user is on video for 30 of the 121 generation rows
  (`runs_nv/gt`), not scored with the cue judge.

## 2026-11-30 — channel map for bodies without a face
- New, additive: `ovfdb/score/body_map.py` + `tests/test_body_map.py`. A per-body table turns a body reader's joint
  angles into rows in the layout of `lanes.FEATURES`, so `cue_judge.score_track` and every judge file run unchanged.
  Lines are native, substituted (the body's declared range laid onto people's measured rise on the replaced column;
  `HUMAN`, from 300 people of 150 CANDOR conversations) or left at people's resting value. First map `g1_turn_bend`
  (Unitree G1: waist turn = head direction and line of sight, forward bend = mouth opening, no blinks). No contract change.
- The body reader (fit of the G1's public MuJoCo model to each frame) is a prototype outside this repo:
  `dualplex/v0/robot/tools/model_fit_reader.py`. Known-pose check on 26 pictures drawn by the pipecat-kinesics page:
  waist turn 0.986 degrees read per degree drawn (median error 0.34 degrees), waist bend 1.002 (0.17 degrees).
  Not yet ported here, not yet run on recordings of a session; no G1 score exists.

## 2026-11-23 — audio-video lag of the avatar recordings: source determined (uncommitted)
- Note `results/av_offset_source.md`; scripts `scripts/av_offset_*`; raw records `runs/av_offset/` (git-ignored).
  Protocol section 11 "Audio-video timing", `plans/WS6-providers-avatar.md` section 6b and section 4 of
  `results/cues_nvidia_generation.md` updated. New: `ovfdb/score/av_timing.py` + `tests/test_av_timing.py`
  (per-vendor chain constants, converter detection, warnings from a session's timing report). No contract change.
- **Result:** the recording chain puts the picture 31 ms (HeyGen), 32 ms (Anam), 40 ms (Tavus) early, constant;
  the rest of each vendor's lag is what Chrome plays. Cue scores stay as recorded; per-clip lag correction is not
  a headline. None of the 363 recordings needs re-recording.
- **Recorder changed** (WS6 section 6b; `ovfdb/harness/web/avatar.html`, new `web/av_probe.js`,
  `providers/playwright_avatar.py`): frame times passed through the conversion (no `-r 30`), `agent.webm` kept, run
  meta gains `av_timing` and `av_chain`. Not yet exercised against a real vendor; verified on localhost with
  `scripts/avatar_recorder_selftest.py`. New avatar runs lack the stored runs' 18 to 20 ms conversion lead.
- **Open:** size of Tavus's late picture and Anam's own content lag need more utterances than 15 sessions hold.
- A persona `ovfdb-harness` was created on a second Tavus account (`TAVUS_API_KEY_ALT`; id in
  `runs/av_offset/vendor/tavus_alt_persona.txt`). That account's plan lacks the stored runs' avatar ("Helen -
  Casual"); the probe sessions used "Brooke" (same model, phoenix-4.5).

## HANDOFF 2026-11-08 (session 6, 2026-10-24 → 11-08) — WS10 planned, bid study done
- **WS10 cue judge** (`plans/WS10-cue-judge.md`, new): a turn-taking predictor trained on human-human Seamless video,
  used as an automatic judge of the *agent's own* turn signalling — yield cues as speaker, start cues (floor bids) as
  listener — scored audio-only / visual-only / audio-visual from one backbone with modality dropout. New
  generation-side dimension, not in the paper. Depends on WS9 and the R2 pipeline in `smart-turn-multimodal-private`.
  Kill gate after phase 1 (visual-only AUC ≥ 0.60 on Seamless test). Phases 0–3 not started.
- **Phase 1a, the Seamless floor-bid study, is done** in the private training repository (`smart-turn-multimodal-private`), branch
  `r2-floor-bids` (4 commits, **not pushed**, not merged): `docs/r2_floor_bids.md` (summary at top, §7 = the
  any-pause hazard follow-up), 33 figures, `scripts/r2_bids_*.py`. Headline: listeners prepare visibly in the last
  1.5 s before speaking (mouth from −1.6 s, head/gaze motion and blink from −0.9 s, nothing at −2 s); that
  preparation has no measurable effect on the speaker (turn ends +0.003 AUC; pauses of any kind at chance). Face
  features exist for site V00 only. The spec's §1b carries the numbers and the decisions they fixed (horizons 0.4 /
  1 s; partner-face branch and bid-effect measure dropped).
- **CANDOR (2026-11-08, same session).** Access to the CANDOR corpus (BetterUp; 1,656 unscripted video calls between
  strangers, licence allows commercial use and shareable Models, no redistribution, 30-day removals) was granted to the
  maintainer's Hugging Face account. Its shipped video features are per-second and useless for the bid study, so the
  replication runs our own extractor on the participant videos. **Done:** `ovfdb/score/lanes.py` (WS10 phase 0: MediaPipe
  Face Landmarker at 10 Hz → `face.npy` (T, 66) + `face.json` with found rate and `av_sync_offset_ms`; ≈ 25× real time on
  the laptop, 100 % faces on the avatar clips), `scripts/candor_prep.py` (archive → per-participant 16 kHz audio, Silero
  VAD, face tracks under `data/candor/proc/<conv>/<uid>/`), `scripts/candor_modal.py` (one container per archive on the
  Modal volume `candor`, video never stored; tested 2026-11-08 on archive 034: 6/6 conversations, tracks match the local
  pilot — commit `db663b4`, details in the script docstring; a `huggingface` secret is needed in the Modal workspace). Pilot on archive 034 (6 conversations, 5 usable, 256 onsets): the Seamless
  bid-study headline reproduces with the open extractor on strangers at a different site — report
  `docs/candor_floor_bids.md` in `smart-turn-multimodal-private`, branch `candor-bids` (loaders `eot/candor.py`, scripts
  `scripts/candor_bids_*.py`). Local media: `data/candor/raw/processed_media_part_034/<conv>/processed/` (git-ignored).
- **Full CANDOR extraction done 2026-11-08 16:03 JST** (1 h 54 min, 34 containers, 1,656/1,656 conversations, no errors;
  per-archive logs in `data/candor/logs_modal/`). Corpus on the Modal volume `candor` under `proc/`; the analysis set is
  local: `data/candor/packed/<conversation_id>.npz` (9.5 GB, 1,656 files — float16 face tracks, VAD regions, face.json and
  channel map per participant; `candor_modal.py::pack`). 3,308 face tracks (4 conversations ship one video) and 3,312 VAD
  tracks, 1,940 h of video at 320 × 240 / 30 fps; face found median 0.970, mean 0.934, 664 videos < 0.9, 37 < 0.5, 7 < 0.1;
  |AV offset| > 300 ms on 301 of 3,305 (mp4's own audio vs mouth — check self-alignment against the mp3-channel VAD before
  trusting those). Four archives were retried by Modal mid-way, so their `logs` lack the per-video summary for 126
  conversations whose tracks are nonetheless complete (verified from the packed files). Launch record: (`modal run --detach scripts/candor_modal.py --archives all`, one detached Modal
  app; local log `data/candor/modal_all.log`). Writes per participant
  `audio16.flac`, `vad.json`, `face.npy`/`face.json` and `frames.npz` (frame times, luma/blur, 125-point landmark subset) and
  per conversation `meta.json`, the shipped stereo mp3 and thumbnail — everything a later cue measure might need, since the
  video is not kept. Expect ≈ 360 CPU-hours, ≈ 1.5 h wall-clock, ≈ 100 GB FLAC + 50 GB mp3 + 60 GB tracks on the volume.
  Fetch with `modal volume get candor proc data/candor/proc_modal` (too big for the laptop; pull subsets or analyse on Modal).
- **WS10 phase 0 done 2026-11-08:** `ovfdb/score/cues.py` (metrics §3 as pure functions, event mining with the WS9 rules,
  `tests/test_cues.py`), `lanes.py` probe pass (rotation + per-file face crop; Seamless is full-body and lost the face on
  43/157 files before). **Gate proxy on Seamless test** (private repo `scripts/seamless_mp_gate.py`, `docs/seamless_mp_gate.md`,
  MediaPipe lanes on the 157 local test videos under `data/seamless/lanes/test/`): start-cue AUC 0.598 at −0.3 s / 0.642 at the
  onset (shuffled 0.538), yield-cue 0.544 (chance; −1 s shift identical). Start cue within reach of a sequence model, yield cue
  is a negative result; extractor choice settled (MediaPipe). Spec §1b updated.
- **Yield timing answered 2026-11-08** (private repo `scripts/yield_timing.py`, `docs/yield_timing.md`, Seamless test): speakers
  signal the end *after* the acoustic offset, not before — end-vs-pause AUC 0.57 in the last second (head motion the one early
  marker, d 0.27), 0.68 within 300 ms after (jaw closes and lips press, smile, gaze/head settle, blinks drop; a pause keeps the
  jaw half open). Spec §3 gained metric 2b (yield-at-offset) and §1b the summary. To replicate on CANDOR: wire the packed
  tracks into `eot/candor.py` (face16 + VAD from the npz; words from the local AWS zip) and run the same script.
- **Onset + offset analyses on both corpora done 2026-11-08** (private repo `docs/cue_timing.md`, per-dataset paper-style summary `docs/findings_cue_timing.md`; scripts `cue_corpus.py`,
  `cue_onset.py`, `cue_offset.py`; CANDOR events `runs/candor/bids/events_all.jsonl`, 1.07 M rows, 112,950 ends). Start-cue
  gate passes on both (0.62 Seamless / 0.70 CANDOR at −0.3 s, shuffled 0.50); yield signal in the first 300 ms after the
  offset on both; head stillness precedes pauses on both (hold cue); post-offset signals are the speaker's own. CANDOR adds a
  ≈ 1 s pre-end smile on social turns. Spec §1b/§3 updated.
- **Gap split done 2026-11-08** (`cue_onset.py --only-gap`, report §1b, findings §2.1b/§3.1b): the listener's start-cue
  ramp is locked to its own onset (0.7–1.0 s ahead in every gap bin, both corpora), so it starts during the speaker's
  speech for gaps < 0.7 s and in the silence otherwise. Silence-vs-silence control (taker vs the speaker's own pauses):
  Seamless chance before the offset, 0.59 at +0.3 s, 0.66 at +1 s; CANDOR 0.61 a second before the offset, flat 0.64 after.
- **Hypotheses register written 2026-11-09** (private repo `docs/hypotheses_cue_signalling.md`): 20 claims about visual cue
  signalling (6 listener, 9 speaker, 5 cross-cutting), each with a prediction, a verdict per corpus and a fixed test for
  data not yet looked at. Timed cues replicate on both corpora; every disagreement involves CANDOR's slow state, for
  which talk type, relationship and medium (video call vs same room) compete. Confirmation data: Seamless dev (80
  conversations, tracks not extracted) and train (1,000; 374 stranger pairs); CANDOR has no untouched conversations,
  only ~98k unsampled turn ends, so a split-half design is proposed. **Correction:** Seamless test is mostly familiar
  pairs (53 of 67 conversations), not strangers as the findings file said; fixed there and in `cue_timing.md`.
- **Five no-new-data checks done 2026-11-09** (private repo `scripts/cue_checks.py`, hypotheses file §6; reports
  `runs/{r2,candor}/cues/checks_*/checks.md`). (A) Matching turn ends and pauses on turn length changes nothing on
  Seamless and removes ~40 % of CANDOR's early listener difference, none of the speaker's pre-end smile. (B) CANDOR's
  readiness posture is not backchannel residue (stronger with the listener silent ≥ 3 s: d 0.31 → 0.40); a third of it
  is a smile. (C) The pre-end smile holds where a word ends at the offset (d 0.23), so not only laughter. (D) Speaker
  and listener faces are near independent within an event (|ρ| ≤ 0.1, no lead): the yield-triggers-start idea has no
  support. (E) The mouth ramp is specific to turn starts: ~0.8–1.6 s before a turn, 0.1–0.5 s before a backchannel —
  relevant to metric 1 (an agent whose mouth opens only at onset reads as backchannelling).
- **Correction 2026-11-09, head stillness:** it is a hold cue on Seamless only. On CANDOR the head slows equally before a
  turn end and a pause (d −0.12 / −0.14 vs mid-turn), so it marks a coming stop, not a pause; the "planning event"
  verdict is withdrawn. Seamless also shows extra head movement ~1 s before a turn end (d +0.41 vs mid-turn). Fixed in
  the hypotheses file (S4–S6), the findings file, the report, and spec §3 metric 4.
- **Filler split at turn ends, 2026-11-09** (`cue_checks.py --only-filler`): on CANDOR the extra early head stillness
  belongs to hesitation fillers (um/uh) only — pauses after one are stiller than other pauses by d −0.28 half a second
  out; trail-off connectives (so/and/but) add nothing; ordinary-word pauses and turn ends slow equally (−0.18 / −0.16).
  Seamless transcripts carry almost no hesitation fillers, so untested there.
- **Gaze-to-partner measure and resolution test, 2026-11-09** (private repo `scripts/cue_gaze.py`; `ovfdb/score/lanes.py`
  gained an optional `face_px` / `--face-px` for resolution-matching experiments, default path unchanged). Speakers look
  back at the partner before a turn end on both corpora: +15 pp of frames in the last 0.5 s vs mid-turn, +14 pp vs a
  pause, single-number AUC end-vs-pause 0.605 (Seamless) / 0.597 (CANDOR) before the offset. The judge needs gaze
  relative to the partner per person (spec note added). Seamless test re-tracked with faces at CANDOR's 79 px
  (`data/seamless/lanes/test_face80/`, 157 files): every effect unchanged (head slowing d −0.32 / −0.32, start-cue AUC
  0.617 / 0.614), so resolution does not explain CANDOR's smaller motion effects.
- **Partner gaze in the yield decoder, 2026-11-09** (`scripts/cue_gaze_decode.py`): end-vs-pause AUC with the four
  partner-gaze columns added — Seamless 0.605 at −0.3 s, 0.726 at +0.3 s (from 0.560 / 0.681); CANDOR 0.641 / 0.720 (from
  0.621 / 0.696). New human reference for metrics 2 and 2b; the judge's inputs should include partner-referenced gaze.
- **Confirmation on unseen data, 2026-11-09** (private repo `scripts/cue_confirm.py`, `scripts/cue_av_gain.py`; hypotheses
  file §9 protocol frozen before scoring, §10 results). Hold-outs: Seamless dev (162 videos fetched and tracked with
  `lanes`, tracks in `data/seamless/lanes/dev`, videos deleted) and 12,000 turn ends / 24,000 pauses of CANDOR never
  sampled before, from the conversation half not used for fitting. Models fitted on the seen data, applied unchanged.
  CANDOR 18 of 18 primary tests confirmed; Seamless 15 of 16 (four smaller than stated). Human reference on unseen
  data, Seamless / CANDOR: start cue at −0.3 s 0.579 [0.54, 0.61] / 0.700; turn end vs pause at −0.3 s 0.578 [0.54, 0.61]
  / 0.643, at +0.3 s 0.674 / 0.722, at +1.0 s 0.764 / 0.754; turn end vs mid-turn at −0.3 s 0.597 / 0.679; gaze at the
  partner, end minus pause +9.1 / +14.0 pp; every model on a face from another conversation 0.50–0.51. **Gate 1 on
  unseen Seamless with the plain model: both pre-event numbers sit just under 0.60 (intervals reach it), the post-stop
  number passes.** Not confirmed: the Seamless listener's floor-taking growing in the first 0.3 s of silence. On top of
  the in-domain audio heads (Seamless dev) the face adds +0.008 / −0.001 / +0.004 AUC at −0.4 / 0 / +0.3 s, none
  distinguishable from zero; with the frozen Smart Turn v3.2 +0.022 / +0.001 / +0.017. Spec §1b and §3 annotated.
- **Corpus differences kept as findings, 2026-11-09** (hypotheses file §11, spec §1b): CANDOR-only cues (listener
  readiness seconds ahead, pre-end smile) and Seamless-only cues (stiller head into a pause) are confirmed on unseen data
  where claimed; literature supports the direction for smiling and head motion, nothing published on the listener's
  pre-speech signals in both media; medium and relationship confounded. The benchmark's agent setting (unknown user,
  video link) matches CANDOR. **Exploratory training-data check** (`scripts/cue_transfer.py`): Seamless-only on both
  tracked splits → start cue 0.638 [0.61, 0.66], end vs mid-turn 0.632, end vs pause before the stop 0.587; CANDOR-only
  model on Seamless dev start cue 0.655; mixing adds nothing. Maintainer decision: Seamless models on Seamless only.
- **Seamless only, five times the data, 2026-11-09 (exploratory)** (private repo `scripts/seamless_train_subset.py`,
  `scripts/cue_seamless_scale.py`, `runs/r2/cues/confirm/scale.md`; hypotheses file §10/§11, spec §1b and metric 1b):
  600 videos of a 300-conversation Seamless train subset (156 stranger / 144 acquainted, fixed seed) tracked into
  `data/seamless/lanes/train` (97.7 % face found, 0 failures, 1.2 GB; videos deleted). Seamless-only models on test +
  subset (353 conversations), scored unchanged on dev: start cue 0.653 [0.61, 0.69] (was 0.579, control 0.525), end vs
  mid-turn 0.631 (was 0.597), end vs pause at +0.3 s 0.701, end vs pause at −0.3 s 0.583 (unchanged). Cross-validated
  over all 424 tracked conversations: 0.660 / 0.644 / 0.735 / 0.627; dev is the low set for end vs pause before the
  stop. Gate 1's start-cue criterion is met on unseen Seamless; most of the earlier gap to CANDOR was training-set size.
  Frozen protocol on the subset: 14 of 16 primary tests confirmed; floor-taking growth in the silence fails again;
  "stiller head into a pause" does not replicate. With the larger models in place of the frozen small one: floor-taking
  growth still absent (+0.007), listener's early taker sign 0.544 [0.53, 0.56] (present, half of CANDOR's 0.591). Strangers vs acquainted in the same room: no statistic differs, and
  Seamless strangers show neither the readiness posture nor the pre-end smile nor the post-end blink of CANDOR, so
  relationship does not produce the CANDOR-side cues. **Tracking the other 700 train conversations (started 2026-11-09 21:03, restarted 2026-11-10 07:34, done 2026-11-10 by 15:45):** the first run froze at 22:29 when the lid
  was closed on battery: the six open downloads kept dead sockets forever because the loader streamed with no
  timeout (`ovfdb/data/seamless.py`, fixed to 60 s per chunk; the fetch script now retries a download three
  times). 123 of 1,400 videos were done at the restart; the rest take about 9 h more with the Mac plugged in and
  the lid open (`caffeinate -is` cannot stop lid-closed sleep on battery). Tracking the other 700 train
  conversations (1,400 videos, about 9 h, six workers) into the same `data/seamless/lanes/train`, log
  `data/seamless/lanes/train_rest_extract.log`; file order from `seamless_train_subset.py --rest-out` (seed 1, so an
  interrupted run leaves a random sample; rerunning skips tracked files). Hold-out rule fixed 2026-11-10 07:40, before any of them was scored: the
  first 200 conversations of that order are a fresh hold-out (`seamless_train_subset.py holdout()`), the other 500 are
  training. `cue_seamless_scale.py` now loads five sets (test, train subset, train extra, hold-out, dev), fits the
  'all training' models on the first three, scores them on dev and the hold-out, and decides the full protocol table on
  the hold-out by the protocol's rules (part 6; dry run passes). Then rerun it when the tracking is done.
  **Moved to Modal 2026-11-10 15:40** after a power scare: `modal_seamless_lanes.py` (private repo root) downloads each
  video in a container, runs the same extractor with the laptop's library versions pinned, and writes the tracks to the
  Modal volume `seamless-lanes` under `/train/<file_id>/`; `--download DIR` copies them into `data/seamless/lanes/train`,
  skipping files already there. On a file tracked both ways the tracks differ by about 1 % of each feature's spread
  (correlation ≥ 0.9998, same face-found flags): x86 vs Apple Silicon inference noise, negligible for the models. The
  laptop run had reached 1,021 of 1,400 when the remaining 378 were submitted to Modal (60 containers).
  **Done 2026-11-10 20:15.** All 2,000 train videos tracked (1,032 + 1 retry on the laptop, 378 on Modal in 5 min; 0
  failures; 3.9 GB), verified complete and loadable. Rerun of `cue_seamless_scale.py` (`runs/r2/cues/confirm/scale2.md`;
  hypotheses file §10 'All of Seamless and a fresh hold-out', §11 update; findings §10 addendum; spec §1 and metric 1b):
  the fresh 187-conversation hold-out scored once by 833-conversation models confirms 14 of 16 primary tests, the same
  14 as the subset (dev had 15 of 16: stiller-head-into-a-pause passed there at +0.15; corrected 2026-11-11). Floor-taking
  growth and stiller-head-into-a-pause are dropped for Seamless (the first fails on all three unseen sets; pooled +0.017 and
  +0.060, real and small); turn end vs pause before the stop is 0.628 [0.60, 0.65] on the hold-out and 0.639 [0.63,
  0.65] cross-validated over 1,091 conversations, equal to CANDOR's 0.643, with dev the odd set at 0.59 for an unknown
  reason; start cue 0.644 hold-out / 0.657 CV (CANDOR 0.700); turn end vs mid-turn 0.641 / 0.651 (0.679); end vs pause
  at +0.3 s 0.723 / 0.739 (0.722); controls 0.48–0.51. Learning curves flat from 353 to 833 conversations (≤ +0.013), so
  the remaining start-cue gap to CANDOR is not data size. Listener's early taker sign 0.558 (present, half of CANDOR);
  readiness posture +0.09 (small, a quarter of CANDOR, same for strangers and acquainted); hesitation stillness (S6) now
  measurable on Seamless and matches CANDOR (−0.195 vs −0.222); blink and downward gaze before speaking confirmed as a
  same-room cue. Relationship (382 vs 695 conversations) separates nothing. Seamless human reference for metric 1b:
  0.63–0.64. **Not done:** audio-plus-visual on CANDOR. The judge's GRU heads (phase 1) are done, next entry.
- **WS10 phase 1, the judge's sequence heads — done 2026-11-11 (session 7, side session).** Small GRU heads (a GRU is a gated recurrent unit, a recurrent network that reads a sequence one step at a time) read the 10 Hz face tracks frame by frame for the four statistics the logistic stand-ins measure, on the stand-ins' own events, rows, per-file z-scores, frames and shuffled-face control (private repo `scripts/cue_gru.py`, report `docs/cue_gru_heads.md`, hypotheses file §10 'The judge's sequence heads', spec §1b last paragraph + phase 1 note). Trained on test + train subset + train extra (833 conversations), configuration chosen on dev only, the 187-conversation hold-out scored once: start cue **0.725** [0.70, 0.75] (logistic 0.644), turn end vs pause at −0.3 s **0.686** (0.628), at +0.3 s **0.787** (0.723), turn end vs mid-turn **0.689** (0.641); paired gains +0.05 to +0.08 with intervals excluding zero; controls 0.48–0.52. **Gate 1 met** with visual-only heads. The start-cue gap to CANDOR's logistic (0.700) was a model gap, not the setting. Before the stop most of the yield gain needs a 2 s window (+0.031 with 1 s, +0.058 with 2 s). Laptop CPU, about a minute per configuration and seed; the overnight runs stalled while the lid was closed on battery (wall clock only). Not built: audio branch / modality dropout, 10 Hz runner (phase 2). *(The CANDOR GRU for the other reference is done, next entry; it withdraws 'the start-cue gap was a model gap'.)*
- **WS10 sequence heads on CANDOR — done 2026-11-11 (side session of session 7).** The same GRU heads trained on CANDOR only, so the two human references compare between like models (private repo: `scripts/cue_gru.py` now takes `--corpus candor` and has a `cross` step; report `docs/cue_gru_heads.md` second part; plot report §4d and summary table; hypotheses file §10 'The sequence heads on CANDOR, and across corpora' and §11; spec §1b 'The sequence heads on CANDOR', metric 1b, gate line, phase 1 note). Split = the confirmatory protocol's: GRUs fitted on the exploration half (already-sampled events of one half of the conversations) minus a validation part (one conversation in five of that half, 144 conversations, used only for early stopping and choosing the configuration), i.e. 608 conversations and about 4,500 positives per statistic, the size of the Seamless training sets; the hold-out (12,000 never-sampled turn ends, 839 conversations of the other half) scored once. All values are AUC with 95 % intervals over conversations: start cue **0.769** [0.76, 0.78] (CANDOR logistic 0.700), turn end vs pause at −0.3 s **0.669** (0.643), at +0.3 s **0.761** (0.722), turn end vs mid-turn **0.706** (0.679); paired gains +0.069 / +0.026 / +0.039 / +0.027, intervals excluding zero; shuffled-face controls 0.495–0.500. **The start-cue gap between the corpora survives between sequence models:** CANDOR 0.769 against Seamless 0.725, +0.045 [+0.016, +0.074] (logistic on the same hold-outs +0.056); the sequence model lifts both by the same amount, so the earlier line 'the gap was a model gap, not the setting' is withdrawn in every document. The three speaker statistics end within 0.03 of each other between the corpora (only +0.3 s excludes zero, Seamless slightly higher). Exploratory cross-corpus check (outside the protocol, nothing chosen): heads scored unchanged on the other corpus's hold-out lose 0.03–0.05 against the heads trained there and stay far above chance (start cue: Seamless-trained 0.734 on CANDOR, CANDOR-trained 0.693 on Seamless). Run outputs `runs/candor/cues/gru/v1/` in the private repo (git-ignored; CANDOR is not redistributable). Laptop CPU, under 10 minutes of training in all. Not done: larger CANDOR heads (about twenty times more events exist than were used; the never-sampled events of the fitting half could be used without touching the hold-out), audio branch / modality dropout, 10 Hz runner (phase 2).
- **WS10 time zero checked against the sound, everything re-timed — done 2026-11-14.** A turn end or pause is timed at the end of a VAD (voice-activity detection) segment, which comes a median 0.12 s (Seamless) and 0.11 s (CANDOR) after the end of clearly audible speech; listener onsets are accurate to 0.03 s; audio and video are in step (median 0 ms per recording). Measured for every event of both corpora on Modal (private repo `modal_audible_ends.py`: 2,296 + 3,183 recordings, about 10 minutes, about $1). Recomputed on both clocks with the full data (`scripts/cue_realign.py`; plot report `docs/cue_timing.md`, 'Where time zero is'): nothing before the stop changes, scores after it are reached about 0.1 s later and meet within a second, the jaw is half closed as audible speech ends, the gaze lead is 1 to 2 points smaller, about 7 points fewer exchanges have the mouth's run-up starting before the speaker's zero. Sequence heads retrained on the audible clock (`scripts/cue_gru_retimed.py`, `modal_gru_retimed.py`, tag `aud`; `docs/cue_gru_heads.md` last section), hold-out AUC, VAD zero → audible zero: Seamless 0.686 → 0.675, 0.787 → 0.769, 0.689 → 0.658; CANDOR 0.669 → 0.663, 0.761 → 0.746, 0.706 → 0.688; start cue unchanged (0.725 / 0.769). **For judge training on the audible clock, the data are saved:** the loudness track of every recording (dB per 10 ms frame, float16, on the events' clock) on the Modal volume `cue-realign` under `env/<corpus>/` and in the private repo under `runs/realign/env/` (0.1 GB Seamless, 1.3 GB CANDOR), the lag of every event row in `runs/realign/out/lags_<corpus>.parquet` (81,238 Seamless, 1,038,018 CANDOR rows), listener-onset lags in `onset_lags_<corpus>.parquet`, and the re-timed training windows under `runs/{r2,candor}/cues/gru/aud/`. **Version 2 (same day, later): everything aligned on the stop was rerun on the audible clock** (private repo, switch `CUE_CLOCK=audible` in `scripts/cue_corpus.py`; 22 steps, 70 minutes on the laptop, `runs/aud_logs/`; results in `runs/{r2,candor}/cues_aud/`, figures in `docs/figures/cues_aud/`). Version 2 is now the current set of numbers: plot report `docs/cue_timing.md` section 'Version 2', sequence heads `docs/cue_gru_heads.md` last section, hypotheses `docs/hypotheses_cue_signalling.md` §11b, this repo's `plans/WS10-cue-judge.md` §1b 'Version 2 of the human references'. Headlines (version 1 → version 2): median gap 0.73 → 0.84 s (Seamless) and 0.74 → 0.84 s (CANDOR); exchanges where the listener's mouth starts to open before the speaker's stop 50 → 43 % and 56 → 49 %; turn end against pause 0.3 s into the silence, plain model, AUC 0.695 → 0.665 and 0.696 → 0.677, at 1.0 s 0.766 → 0.774 and 0.727 → 0.743; gaze lead in the last 0.5 s +15.7 → +13.7 points and +14.1 → +13.0 points; jaw half closed 0.11 s before the stop → 0.02 s after it (Seamless), 0.07 s before → 0.04 s after (CANDOR). Frozen protocol rerun (primary tests confirmed of tests run): CANDOR hold-out 18 of 18 (as before); Seamless fresh hold-out 16 of 16 (was 14 of 16); Seamless dev 14 of 16 (was 15 of 16); Seamless train subset 14 of 16 (as before). The sets had been scored once already, so this is a re-timing, not a second confirmation. Cross-corpus check with the retrained heads: a head moved to the other corpus loses 0.03 to 0.04 AUC. The blog page (private repo `docs/blog/turn-taking-faces/`) and the public figure (`docs/post/turn_cues_post.png`) now use version 2 only (private repo commit `1a763e0`).
- **WS10 gaze measure checked, judge's gaze inputs re-planned — 2026-11-14.** Prompted by the blog's Figure 8 clip (the speaker's eyes come back at a turn end), whose 0/1 'looking at the partner' trace did not match the video. Findings (spec §1b, 'What the partner-gaze measure is and is not'): the measure puts head yaw / pitch and iris position into one distance as separate numbers, so a head that tilts while the eyes stay on the partner counts as looking away, and the tracker's numbers show no head–eye counter-rotation that could correct it; the 0/1 label flickers (2.7 % of Seamless test frames are one-sample blips, 46 % of label changes); the GRU heads read the continuous features and are unaffected; the published turn-end effect holds with the iris alone (version 2, last 0.5 s, turn end minus pause: eyes only +14.0 / +13.0 points Seamless / CANDOR, head + eyes +13.7 / +13.0, head only +8.8 / +9.0). Plan (spec §5 phase 2, 'Gaze inputs', not started): head direction, eye direction in the head and gaze on the partner as three separate inputs, the partner being the camera for avatars; a hand-labelled pilot (about 300 frames per source) decides by gate G whether a geometric MediaPipe eye angle or a dedicated gaze model beats the current label before anything is re-tracked. Blog (private repo, branch `candor-bids`, commit `0cbc3c2`, not pushed): Figure 8 clip replaced by Seamless `V00_S0155_I00000313_P0222` at 97.42 s (a sideways glance with a still head, eyes back 0.6 s before the stop; settings and the two rejected clips in `scripts/cue_post_clips.py`), the post clip `docs/post/clips/gaze_returns.mp4` regenerated; 'looking at the partner' defined in the measurement section, the gaze paragraph and the Limits item reworded with the eyes-only check. The public figure `docs/post/turn_cues_post.png` still shows the gaze share without the definition.
- **WS10 judge as a scorer of agents — in progress, claimed 2026-11-21.** Step 1 of the plan in the dualplex repository (`judge-reward-rl-plan.md`: turn-taking movements trained by reinforcement learning with the judge's output as reward). All work is in the private repo `smart-turn-multimodal-private`, branch `candor-bids`, uncommitted: `scripts/cue_gru_inputs.py` (the sequence heads retrained on the columns an agent's body can supply: head direction only, 7 columns; head and eye direction, 20; those plus mouth opening and blinks, 25), `scripts/cue_gru_fixed_scale.py` (one fixed divisor per feature for everybody in place of each person's own standard deviation, which an agent does not have), `eot/cue_scorer.py` with `tests/test_cue_scorer.py` (a differentiable function from an agent's 10 Hz movement track and event times to the heads' probabilities, and the capped reward), `scripts/cue_agent_score.py` (packs the chosen heads into one bundle file and records how they score people). Training and selection sets only; **the hold-outs are not read** (the scripts refuse them). Selection-set AUC with each person's own standard deviation as divisor (Seamless dev / the validation part of CANDOR's exploration half; optimistic by the choice of configuration): head only 0.650 / 0.664 for the start cue, 0.613 / 0.621 turn end against pause before the stop, 0.654 / 0.685 after it, 0.640 / 0.654 turn end against mid-turn; head, eyes, mouth opening and blinks 0.753 / 0.760, 0.635 / 0.664, 0.728 / 0.750, 0.661 / 0.680; all columns 0.763 / 0.762, 0.652 / 0.683, 0.764 / 0.759, 0.672 / 0.692 (private repo `runs/cue_gru_inputs/table.md`). The fixed-divisor retraining is running for Seamless; not started for CANDOR. This is not the phase 2 runner of the spec (video in, tracks out), which stays unbuilt.
- **WS10 gaze inputs: labelling pilot withdrawn, label-free test done — 2026-11-21.** The pilot's label ('eyes on the partner' on single frames) cannot be given, since the partner is off camera at an unknown place. In its place (spec §5 phase 2, 'Gaze inputs'; private repo `scripts/cue_gaze_angle.py`, uncommitted): while a listener's head turns, the eye's angle in the head must change by about −1 degree per degree of head change. Read as the eye's angle in the head, as the current partner-gaze measure assumes, the stored iris offset gives −0.19 / −0.07 (horizontal / vertical) on Seamless and +0.16 / +0.02 on CANDOR; read as gaze relative to the camera it gives −1.22 / −1.06 and −0.86 / −0.99. **The iris offset already measures gaze relative to the camera, so the current measure counts the head twice.** The two eyes agree (correlation 0.78 horizontal, 0.44 vertical on 109 Seamless test files), per-frame noise is about 1.7 to 2.0 degrees, so horizontal gaze is usable and vertical gaze is close to the noise. Consequence: no re-tracking and no dedicated gaze model for now; the three inputs (head direction, gaze direction, eye in head, all in degrees) and gaze on the partner are computed from the stored tracks. Not done: the gain (degrees per eye width of offset) is from anatomy and needs one calibration against known angles; the new columns, version 3 of the gaze statistics and the retrained heads.
- **WS10 gaze inputs version 3 built, heads retrained — 2026-11-21.** Private repo `smart-turn-multimodal-private`, branch `candor-bids`, uncommitted: `scripts/cue_gru_gaze.py` (gaze direction relative to the camera in degrees from the stored iris offset and head angle, head counted once; partner direction = median gaze direction over the person's listening frames; inputs: gaze and eye-in-head direction relative to the partner, the angle between gaze and partner, the angle between head and partner, and their frame-to-frame changes; causal 3-frame mean), `modal_gru_inputs.py` (model selection on Modal, 32 jobs per corpus; hold-outs neither uploaded nor read). Selection-set AUC (area under the receiver operating characteristic curve; Seamless dev / validation part of CANDOR's exploration half), fixed scale, tasks in the order listener about to speak / turn end vs pause at −0.3 s / turn end vs pause at +0.3 s / turn end vs mid-turn. Head only with the head-to-partner angle (8 columns): Seamless 0.663, 0.627, 0.680, 0.635; CANDOR 0.664, 0.635, 0.699, 0.645. Head and gaze (16 columns): 0.700, 0.661, 0.710, 0.650; CANDOR 0.682, 0.671, 0.730, 0.670. Those plus mouth opening and blinks (21 columns): 0.761, 0.655, 0.735, 0.645; CANDOR 0.756, 0.675, 0.758, 0.672. Every face column with the old gaze columns replaced (61 columns): 0.755, 0.660, 0.743, 0.666; CANDOR 0.760, 0.672, 0.750, 0.679. **Against the old gaze columns on the same fixed scale the change is −0.016 to +0.019 AUC on Seamless and −0.010 to +0.008 on CANDOR, inside the 95 % intervals (about ±0.04 and ±0.02): the version 3 inputs keep the accuracy with fewer columns, in degrees that an agent can supply, and do not raise it.** The fixed scale costs at most 0.009 AUC on CANDOR's full input set (0.017 on Seamless). Judge files for scoring agents, with the human reference values, written for both corpora and the three agent input sets (`runs/cue_gru_inputs/judge_<corpus>_{head3,gaze3,avatar3}.pt`; each reproduces its selection AUC to 1e-6). Table: `runs/cue_gru_inputs/table.md`. Open: the gain of the gaze formula (2.76, anatomical) is not calibrated against known angles; the S9 gaze statistics have not been rerun as version 3.
- **WS10 gaze formula checked against known angles: the 2026-11-21 reading is wrong — 2026-11-22.** Columbia Gaze Data Set (Smith et al., UIST 2013; non-commercial use only; 56 people, 5,880 photographs, head at 0, ±15, ±30 degrees, gaze labelled relative to the camera at 0, ±5, ±10, ±15 degrees horizontally and 0, ±10 degrees vertically), each photograph measured with the tracker of our video tracks (`modal_columbia_gaze.py`, `scripts/cue_gaze_calibrate.py` in the private repo, uncommitted; report `runs/columbia_gaze/calibration.md`). **The stored iris offset is the eye's angle in the head, not the gaze relative to the camera**: with the head turned 30 degrees and the eyes on the lens the offset is ±0.10 to 0.12 eye widths where the camera reading requires 0. Gaze = tracked head yaw + asin(gain × iris offset) reproduces the labelled gaze with a median absolute error of 2.9 degrees (90th percentile 8.9 degrees) at gain 3.2; the camera reading used by version 3 of the gaze inputs gives 9.4 degrees (15 to 17 degrees at head ±30). Horizontal gain per person at head 0: quartiles 2.89, 3.18, 3.56 (the anatomical 2.76 is low). Vertical: the offset moves 0.037 eye widths over 20 degrees of gaze (about a third of the horizontal sensitivity; within-person R squared 0.52), so vertical gaze from this measure stays weak. Tracked head yaw is 0.75 degrees per nominal degree. **Consequences:** the statements of 2026-11-21 that the old partner-gaze measure 'counts the head twice' and that the offset 'already measures gaze relative to the camera' are withdrawn; the counter-rotation test assumed that listeners hold their gaze still while the head turns, and its result is better read as the eyes moving with the head in those movements. Version 3 of the gaze inputs is built on the wrong reading (its 'gaze' column is the eye-in-head angle and its 'eye-in-head' column subtracts the head a second time); the retrained heads and the six judge files of 2026-11-21 remain valid as trained models but their column names do not mean what they say. To do: rebuild the inputs with gaze = head + eye-in-head at the measured gain and retrain.
- **WS10 gaze inputs version 4 (corrected formula) built, heads retrained — 2026-11-22.** Gaze = tracked head angle + asin(3.2 × iris offset); partner direction = median of that gaze over the person's listening frames; same nine columns and names as version 3 (`scripts/cue_gru_gaze.py --version 4`, windows tagged `audgaze4`, private repo, uncommitted). Selection-set AUC (Seamless dev / validation part of CANDOR's exploration half), fixed scale, tasks in the order listener about to speak / turn end vs pause at −0.3 s / turn end vs pause at +0.3 s / turn end vs mid-turn. Head and gaze (16 columns): Seamless 0.700, 0.661, 0.711, 0.650; CANDOR 0.683, 0.674, 0.729, 0.672. Those plus mouth opening and blinks (21 columns): 0.762, 0.655, 0.739, 0.653; CANDOR 0.755, 0.682, 0.760, 0.674. Every face column (61 columns): Seamless 0.760, 0.662, 0.744, 0.674; CANDOR 0.758, 0.675, 0.755, 0.681. **Against version 3 the change is at most 0.008 AUC in either direction, and against the original tracker-unit gaze columns at most about 0.02, all inside the 95 % intervals (about ±0.04 on Seamless, ±0.02 on CANDOR): the correction makes the columns mean what their names say and does not change accuracy**, since a recurrent head can recombine head angle and iris offset itself. Judge files with human reference values: `runs/cue_gru_inputs/judge_<corpus>_{gaze4,avatar4}.pt` (head only is unchanged: `judge_<corpus>_head3.pt`); the version 3 files `*_gaze3.pt`, `*_avatar3.pt` are superseded. A label-free per-person gain was tested two ways and does not work: frame-by-frame counter-rotation (2026-11-21), and the trade-off between median head angle and median iris offset across recordings (slope +0.02 to +0.04 where a fixed camera-to-partner geometry predicts −0.31; `runs/cue_gaze_angle/listening_medians_*.csv`). Evaluation of agents is from their output video through the same tracker (dualplex `judge-reward-rl-plan.md`, step 1, rewritten 2026-11-22).
- **WS10 cue judge from video (the evaluation path), first pass — 2026-11-22.** Agents scored from their output video through the tracker of the human tracks, nothing read from internal state (private repo, uncommitted: `scripts/cue_video_track.py`, `scripts/cue_video_score.py`; outputs `runs/cue_video/`, every scored event in `events_<corpus>_<inputs>.csv`). Data: the NVIDIA runs' 121 clips per avatar (Anam, HeyGen, Tavus) and the 202 videos of the people in the same clips; speech by one voice-activity detector for all; events by `cues.mine_events`. The feature code reproduces the training features exactly on 6 Seamless files (difference 0). **Tracker on avatars:** face found in a median 100 % of frames on all three (worst clip 90.6 %, Tavus); no avatar is near the stop condition of 10 % lost frames. Avatars move less than people within a clip: head yaw spread 0.7 to 1.4 degrees against 1.9; iris offset spread 0.007 to 0.018 eye widths against 0.028; blink frames 6 to 16 % against 21 %. **Start cue ('about to speak' against listening), AUC with 95 % interval over clips, CANDOR-trained judge, avatar input set (21 columns):** people 0.800 [0.755, 0.839] (the judge's own selection-set AUC is 0.755, so the judge carries over to a third corpus through this path); HeyGen 0.653 [0.594, 0.708]; Anam 0.607 [0.551, 0.676]; Tavus 0.552 [0.498, 0.606]. Seamless-trained judge: people 0.751; Anam 0.613; Tavus 0.563; HeyGen 0.555. Head and gaze only (16 columns), CANDOR judge: people 0.703; avatars 0.564 to 0.586. Head only (8 columns): people 0.653; avatars 0.547 to 0.570. **Turn-end tasks: 12 to 22 true events per party, intervals of ±0.1 to ±0.2; no conclusion.** Caveats: the two judges disagree on the order of HeyGen and Anam; the people are video-call participants and the avatars answer them, so the party kinds differ in more than the face; AUC is within a party kind (its own events against its own non-events).
- **WS10 findings collected for publication — 2026-11-23.** `results/cue_judge_findings.md`: facts to keep straight, the measure in brief, findings with figures, the two corrections made to the measure, what may not be claimed, and what is open before publication (CANDOR notice text and place of publication of the judge files, cue table in `ovfdb report`, one-time hold-out test, the below-chance other-face scores).
- **WS10 turn end against mid-turn restricted to full-speech windows — 2026-11-23.** `cue_judge.events` now gives `ends_full` (turn ends of utterances of at least `FULL_WINDOW_S` = 2.3 s) and mid-turn moments at least 2.3 s into an utterance with 1 s to come; `asks()["endmid"]` uses them; 15 tests. The mid-turn network was retrained on such moments (6 Modal jobs; the other questions' windows are byte-identical) and the `*_v2.npz` files re-exported. Selection conversations, 21-column input set: CANDOR 0.683 (version 1 network on the same moments 0.664), Seamless 0.592 (0.577). NVIDIA clips, CANDOR judge: people 0.77 [0.68, 0.86] on 44 turn ends, HeyGen 0.57, Anam 0.57, Tavus 0.62; Seamless judge 0.75 and 0.57 to 0.62. This supersedes the 0.84 against 0.40 to 0.51 of the entry below, which was mostly speech history. Turn end against pause was tested for the same effect and is affected little (0.81 all, 0.77 and 0.72 within long and short utterances); its rule is unchanged. Scores before this change are kept as `cues_summary_v2_before_full_window.json`.
- **WS10 judge retrained on its own event rules (version 2 files) — 2026-11-23.** The heads were retrained on the same recordings relabelled with `cue_judge.events` (private repo `scripts/cue_gru_rules.py`; 30 jobs on Modal: 5 questions × 3 input sets × 2 corpora; hold-out sets not read). New files `data/models/cue_judge_<corpus>_<inputs>_v2.npz`, with a separate network for the bid before a short utterance; `ovfdb score-cues` now defaults to `cue_judge_candor_avatar4_v2.npz`; version 1 files still load. On the selection conversations under the new rules (21-column input set), version 1 → version 2 AUC: CANDOR bid 0.691 → 0.718, short bid 0.604 → 0.631, turn end against pause 0.654 → 0.700 (before the stop) and 0.694 → 0.727 (in the silence), turn end against mid-turn 0.658 → 0.756; Seamless 0.666 → 0.696, 0.608 → 0.636, 0.678 → 0.723, 0.713 → 0.752, 0.554 → 0.645. People of the NVIDIA clips (CANDOR judge): 0.73 / 0.65 / 0.81 / 0.81 / 0.84; avatars 0.55 to 0.57 on the bid, HeyGen 0.47 to 0.49 on turn end against pause, 0.40 to 0.51 on turn end against mid-turn. The two judges now agree on people for every question (within 0.04), including turn end against mid-turn (0.84 and 0.86; version 1 gave 0.66 and 0.51). **Checks redone with version 2** (results note §3 to §6a): lead of the bid, timing correction (Anam and Tavus bid 0.63 and 0.65 after correction), another conversation's face (0.42 to 0.50 for people; the earlier check paired 30 of 202 people with their own partner and is replaced), input scrambling. **Turn end against mid-turn is confounded by speech history:** people's turn-ending utterances in these clips are short (median 0.8 s into the utterance at the end, against 6.5 s at mid-turn moments), and the mouth carries 0.207 of the AUC; where the party speaks throughout both windows people score 0.70, avatars 0.52 to 0.56. **Open:** match mid-turn moments to turn ends by time into the utterance and retrain that network; test whether turn end against pause is affected (mouth now carries 0.095). Version 1 per-clip scores are kept as `cues_v1.json`. One Modal job was lost silently again (CANDOR, 16-column input set, short bid) and was rerun.
- **WS10 cue judge delivered into OpenVideoFDB (branch `ws10-cue-judge`) — 2026-11-22.** `ovfdb/score/cue_judge.py` (numpy only: features, the networks' forward pass, events, per-run scoring), `ovfdb score-cues <run>` and `ovfdb score-cues --people <manifest>`, `tests/test_cue_judge.py` (11 tests), `docs/protocol.md` §11, `results/cues_nvidia_generation.md`. Judge files are written by the private repo (`cue_agent_score.py export-ovfdb`) into `data/models/cue_judge_<corpus>_<inputs>.npz` (not in git). The port gives the training repository's probabilities to four decimals on 803 questions. **All four questions validated on people never seen in training** (202 videos of the NVIDIA test clips, CANDOR judge): 0.80 / 0.67 / 0.77 / 0.66 against 0.76 / 0.68 / 0.76 / 0.67 on the judge's own selection set. Avatars: before speaking 0.55 to 0.65; before stopping (turn end against pause at −0.3 s) Anam and HeyGen 0.49, Tavus 0.57. Turn ends are counted by the party's own silence of 2 s (`rule="own"`; the exchange rule finds 12 to 22 per party kind). Controls: another clip's face 0.40 to 0.59; questions asked 2 s early move towards 0.5. Audio-video offset: people +8 ms, HeyGen −72 ms (steady), Anam and Tavus vary by hundreds of ms between clips; correcting it raises Anam and Tavus before speaking to 0.65 to 0.66 and changes no finding. **Open before release:** (1) copy the CANDOR notice text from the licence and decide where judge files are published; (2) cause of the Anam and Tavus offsets (vendor stream or our recorder); (3) the avatars are not ranked: the two judges disagree on their order; (4) `ovfdb report` has no cue table yet; (5) rating study with viewers (phase 4).
- **WS10 correction to the question read in the silence — 2026-11-22.** As first committed, 'turn end against pause, 0.3 s into the silence' counted pauses of any length; 56 to 82 % of pauses are shorter than 0.6 s, so the party was speaking again when the face was read, and avatars scored 0.62 to 0.84. The claim that the question 'is answered by the mouth closing' was untested and is withdrawn. Now a pause counts for this question only if it lasts at least 0.6 s (`IN_SILENCE_MIN_PAUSE_S`): people 0.71 [0.65, 0.77], Anam 0.57, Tavus 0.52, HeyGen 0.50 (CANDOR judge; Seamless judge 0.70 / 0.59 / 0.47 / 0.49). The question separates people from avatars after all. Turn end against mid-turn on people: scrambling head movement costs 0.056 AUC, mouth 0.043, gaze direction and gaze on the partner 0.032; no group works alone (`results/cues_nvidia_generation.md` §3b). The judge's own-corpus reference for the in-silence question (0.76) still uses pauses of any length and should be recomputed with the same condition.
- **WS10 judge events aligned with the action-token experiments; bid matched on speech history — 2026-11-22.** `cue_judge.events` now uses the definitions of dualplex `action-token-experiments.md` (§4.2, §5), so a model trained to emit `<long>`, `<short>`, `<end>` and `<pause>` tokens is scored on the events they announce: utterances join voiced regions under 0.64 s apart; a bid precedes an utterance's first sound (long: at least 1 s); end against pause by who speaks next within 3 s. A bid's non-event is a listening moment at the same time since the party's last speech: with any listening moment the judge's 3.4 s window held the party's own earlier speech in 61 % of people's bids, which inflated the first figures (people 0.80; clean or matched 0.72 to 0.73). The earlier 'own' and 'exchange' rules and the 0.6 s pause condition are gone (a pause now lasts at least 0.64 s by construction). Results on the NVIDIA clips, CANDOR judge, people / HeyGen / Anam / Tavus: bid before a long utterance 0.72 / 0.60 / 0.59 / 0.53; turn end against pause before the stop 0.73 / 0.51 / 0.62 / 0.54 (Anam and Tavus have 22 and 18 pauses); in the silence 0.76 / 0.58 / 0.63 / 0.50; turn end against mid-turn 0.66 / 0.56 / 0.59 / 0.59. People's bid is readable up to 2 s ahead (0.60) and strongest in the last second. The bid is read from the mouth (scrambling it costs 0.131 AUC in people), the turn end against pause from gaze (0.110), which no avatar's gaze carries. **Two cautions:** after correcting each clip's audio-video offset Anam and Tavus score 0.66 on the bid, overlapping people, so their bid finding depends on whether the offsets are the vendors' or our recorder's; and turn end against mid-turn is at chance for people under the Seamless judge (0.51), so it is not a stable measure. The judges are still trained with the corpora's own event rules; retraining with the aligned rules is open. `results/cues_nvidia_generation.md` rewritten; 14 tests.
- **WS10 event rules checked against people alone (Seamless, CANDOR) — 2026-11-22.** Private repo `scripts/cue_event_rules.py` (uncommitted), reports `runs/cue_event_rules/report_{seamless,candor}.md`; training conversations only (Seamless 61,779 speech starts, CANDOR 377,134), no model, mouth opening on each person's own scale (0 = not speaking, 1 = speaking). (1) *Own silence before a start (the 0.64 s join):* the share of starts before which the mouth had closed rises smoothly with the silence, from 28 % at 0.1 to 0.3 s to 96 to 97 % beyond 5 s, and passes 50 % in the 0.64 to 0.8 s band on both corpora (Seamless 50 % [48, 52], CANDOR 49 % [48, 50]); the median lowest mouth in the silence falls below 'closed' in the same band. 0.64 s is therefore supported as the point from which a start has, more often than not, its own run-up; there is no step. (2) *Long against short (1 s):* the lead of the half-open mouth grows smoothly with the length of the speech that follows (starts with a lead of 0.3 s or more: 28 to 30 % for 0.3 to 0.5 s of speech, 49 to 53 % for 4 s or more); nothing marks 1 s. The split is a convention, not a boundary in behaviour. (3) *The 3 s limit after a stop:* someone speaks within 1 s after 85 to 86 % of stops, within 2 s after 95 to 97 %, within 3 s after 97 to 99 %; and who speaks first becomes a coin flip beyond 2 s (the same party in 51 % at 2 to 3 s on both corpora, against 80 to 86 % at 0.2 to 0.64 s). The informative limit is 2 s; 3 s adds 2 % of stops that carry no information. (4) *Lead of the bid:* the mouth alone separates a start from listening with AUC 0.74 / 0.75 at 0.1 s before the first sound, 0.68 / 0.69 at 0.4 s, 0.64 / 0.66 at 0.64 s, 0.60 / 0.63 at 1 s, 0.57 / 0.60 at 1.5 s (Seamless / CANDOR); the median mouth is half open about 0.47 s (Seamless) and 0.64 s (CANDOR) before the first sound. No lead is singled out; the choice is a trade-off along this curve. Detector ends lie about 0.11 s after the audible end, so audible silences are about 0.1 s longer than stated. Decided 2026-11-22: the limit after a stop is 2 s; the long/short split stays at 1 s, stated as a convention; 0.64 s stays, with this evidence in place of the reference to the action-token experiments. With 2 s, people score 0.76 and 0.78 on turn end against pause (were 0.73 and 0.76 with 3 s); HeyGen 0.49 and 0.52; Anam and Tavus have 8 and 16 pauses and are not scored on those two questions.
- **WS10 bid effect re-tested with the speaker's gaze as control: still none — 2026-11-22.** Follow-up to the bid study's null (§1b of the WS10 plan), which could not split by where the speaker looks. Private repo `scripts/cue_bid_reaction.py` (uncommitted), MediaPipe tracks, training and selection conversations only (CANDOR 1,208 listeners in 605 conversations; Seamless 1,408 in 801); reports `runs/cue_bid_reaction/{candor,seamless}.md`. Bid = the listener's mouth opening while silent (jawOpen, last 0.5 s against 1 to 2 s earlier; no trained model). Speaker looking = thirds of the speaker's own gaze-on-partner angle (version 4) over the 0.5 s before. **Test 1** (bids while the speaker talks against matched moments; CANDOR 78,581 bids, Seamless 12,569): the speaker stops within 1 s more often after a bid (ratio 1.29 [1.26, 1.32] CANDOR, 1.10 [1.06, 1.14] Seamless), but equally whether looking at the listener or away (CANDOR 1.28 against 1.24; ratio of the two 1.04 [1.00, 1.08] at 1 s and 1.03 [1.00, 1.06] at 2 s; Seamless 0.94 [0.86, 1.04] and 1.04 [0.97, 1.12]); among moments after which the listener stays silent for 1 s the excess is 1.12 on CANDOR and absent on Seamless (0.98). An excess that does not depend on the speaker seeing the listener is what a shared cause gives (both hear the sentence ending; the listener's own start follows 16 % of bids against 9 to 11 % of matched moments). **Test 2** (the listener starts a real turn over the speaker; 12,951 starts CANDOR, 2,807 Seamless): the speaker yields within 1 s in 46.2 % (CANDOR) and 36.3 % (Seamless); the strongest third of preceding bids against the weakest third changes that by a ratio of 1.02 [0.97, 1.07] and 1.05 [0.94, 1.17], with no dependence on the speaker's gaze (1.08 [0.98, 1.20] and 0.90 [0.68, 1.20]); backchannel starts (yield 13.0 % and 8.8 %) likewise. **Reading:** no evidence in either corpus that a visible bid changes what the speaker does; on CANDOR any vision-mediated effect on the stop rate is bounded at about 8 % relative. Side observation: speakers stop and yield more when their gaze is on the listener (CANDOR yield 51 to 52 % on, 45 to 48 % away), whatever the bid. Limits: observational; one bid feature; the bid threshold is each listener's own 90th percentile, so many bids are small movements.
- **Plot report brought up to the full Seamless data, 2026-11-11** (private repo `docs/cue_timing.md`, the document that
  embeds the figures). The four cue scripts take `--split all` (a combined corpus class reads test, dev and train) and
  were rerun on all 1,091 conversations (`runs/r2/cues/{onset,offset,gaze,checks}_all/`, figures `seamless_all_*.png`);
  `scripts/cue_summary_figs.py` draws two summary figures from stored results (the two corpora side by side per
  statistic; the Seamless learning curves). The report opens with a summary of agreements and disagreements, has
  full-data rows in every table, and new sections on partner gaze, matched checks, and unseen-data results including the
  GRU hold-out scores. Withdrawn there: head stillness as a hold cue (difference +0.06 on full Seamless, CANDOR +0.04),
  and 'the Seamless listener foretells nothing' (0.56 against CANDOR's 0.59). New from the matched checks: the start cue
  is specific to turn starts on both corpora (backchannels ramp for 0.5 s at a fifth of the size); the pre-end smile
  exists on both where a turn trails off without words, and only on CANDOR where it ends on a word. Model scores are
  comparable across corpora only between like models: no GRU has been trained on CANDOR. The first checks run crashed
  overnight (the combined corpus returned no backchannels; fixed, rerun in 2 min).
- **Next:** (1) the remaining bid-study analyses on CANDOR (abandoned bids, slices by quality flags / know-your-partner,
  backchannels) and the words-in-last-second split of CANDOR's pre-end smile of the bid study on the whole corpus
  and the Seamless/MediaPipe cell (157 local test videos) to separate site from extractor; (2) WS10 phase 0 remainder
  here (`ovfdb/score/cues.py` metrics with synthetic-track tests, face-found rate + AV offset table on the avatar runs);
  (3) decide whether the WS10 judge trains on CANDOR (commercial) instead of Seamless (NC) — spec §2 licence line.
  WS9 (end-of-turn set) is still only on branch `ws9-endpointing-private`. Independent of WS10, the earlier "Next" list
  (Tavus perception rows, second judge, Seamless v1 model runs) still stands.

## HANDOFF 2026-10-17 (end of session 3) — read this first
**v0.1.0 is released** (GitHub `OpenHRIai/OpenVideoFDB` + tag/release, HF dataset `OpenHRI/open-videofdb`).
Remotes in this checkout: `origin` = the private working repository (full history), `openhri` = OpenHRIai/OpenVideoFDB
(public). Since 2026-12-01 the public repository receives releases only, each as one squashed commit made on the local
branch `public` (see "Releases" under Contract changes). Never push a working branch to `openhri`.
Announcement drafts: `docs/announcement.md`; final example video (not in git): `data/announcement/example_laughter_frisbee.mp4`.

### Done in session 3: the four model configurations on the full NVIDIA test split (226 rows / 172 clips)
`runs_nv/{gemini_live,openai_realtime}_{av,a2a}` streamed (16:04–18:08, four in parallel, concurrency 2; one
network drop at 16:39 cut 6 clip streams → dirs deleted and re-streamed; one process restart at 17:10, resumed),
scored (`ovfdb score … --manifest manifest/nvidia_test.jsonl`, ≈$1.35 judge per run) and reported with
`ovfdb report … --per-dynamic --out results/nvidia_test.md`. README "Results" updated.
Headline (overall / TOR-Align / median latency; paper in brackets): Gemini AV2A 3.00 / 57 % / 1192 ms [2.84 / 66 % /
1720], Gemini A2A 3.13 / 59 % / 1172 [3.03 / 69 % / 1240], gpt-realtime AV2A 3.00 / 56 % / 1412 [2.75 / 72 % / 5400],
gpt-realtime A2A 2.88 / 60 % / 1108 [2.97 / 67 % / 4440]. Visual-stream ignorance reproduces (AV2A ≈ A2A).
Deviations worth a look: Conv. Flow 0.4–1.1 above the paper, Gemini Fluency 0.4–0.5 below, TOR-Align ≈ 10 pt below,
gpt-realtime latency 3–4 s below (onset definition). Verbal Backchanneling 0 % for every run incl. random (no agent
backchannels inside the 1 s window). Notes at the end of `results/nvidia_test.md`.
Re-running: `ovfdb run` is resumable (skips dirs with run.json); a connection drop leaves a run.json with
`errors` — delete that dir and rerun. `ovfdb score` skips existing timing.json/judge.json unless `--force`.

### Gotchas learned today
- Dual-bucket clips swap user/partner between buckets → run dirs `<clip_id>__<bucket>` (`schema.run_dir_names`);
  `report --manifest` filters on the clip_id stored in each row's JSON.
- `score`/`score-timing` without `--manifest` fall back to run.json meta → `<run_dir>/manifest.jsonl` → v0; always pass it.
- NVIDIA rows have no mining evidence → the judge gets `GENERIC_CUES` ("Annotated cue: …"); that line took the human
  reference on Laughter from 3.11 to 3.86 (= paper).
- Stay-silent rule passes an agent talking through a 1 s window; continue-speaking passes vacuously when the agent was
  silent before the window. Paper rules as written; the judge axes catch both. Documented in results notes.
- The NVIDIA licence allows publishing results, forbids redistributing data/derivatives: `runs_nv/`, `data/nvidia/`,
  `manifest/nvidia_*` stay local (all git-ignored). No NVIDIA frames in posts (academic publications only).

### WS6b avatar runs — state (2026-10-16 evening, session 3)
- Harness: `ovfdb/harness/providers/playwright_avatar.py` + `harness/web/avatar.html` (headless Chrome via Playwright
  `channel="chrome"`; the clip is the user's camera+mic; remote avatar recorded to `agent.mp4` aligned to clip t=0;
  AudioWorklet PCM → AudioOut; `run_manifest(bucket=..., partner_video_first=...)`; vendor quota → run aborts).
  Providers `tavus` (CVI full pipeline, Raven perception sees the user → AV2AV, stock Phoenix-4.5 "Helen - Casual",
  LLM tavus-gemma-4, persona cached in `.tavus_persona`) and `anam` (audio-only input → A2AV, stock Cara-4 "Mia",
  Anam-hosted Gemini 3 Flash; `getUserMedia` is overridden in the page so the SDK's mic = the clip — without that
  Anam never hears the user and monologues "it's been quiet").
- Runs on the 121 generation rows (human-reference rows first): `runs_nv/tavus_av2av` **done and scored** (see the generation notes in results/nvidia_test.md for run facts);
  `runs_nv/anam_a2av` **done** (121 rows over five free-tier keys ANAM_API_KEY..KEY5, three parallel shards via
  `shard=(i,3)` with `ANAM_API_KEY` exported per process; "Concurrency limit" right after a close is transient and
  retried; "Usage limit" aborts the shard cleanly, no run.json). Same command to resume/re-run:
  `uv run python -c "from ovfdb.harness import streamer; streamer.run_manifest('manifest/nvidia_test.jsonl', provider='anam', mode='a2a', out='runs_nv/anam_a2av', concurrency=1, bucket='generation', partner_video_first=True)"`
- Generation-judge width ablation (2026-10-16, gt 30 rows, gpt-4o): 512 px frames give 4.17 / 3.20 / 2.83 / 3.40 vs
  256 px 4.17 / 3.30 / 3.00 / 3.49 (paper 4.42 / 4.14 / 3.18 / 3.92) — pane size is not what holds Affect Match down;
  keep the paper's 256 px. Remaining suspects: no agent-side visual/audio captions in our payload, judge version.
- Cost model (measured): Tavus bills ≈ clip + 19 s per row, Anam ≈ clip + 5 s; 121 generation rows = 105 clip min →
  Tavus ≈ 145 min, Anam ≈ 125 min; perception rows would add about the same again. Plans: Tavus Starter $59/100 min
  + $0.37/min, Growth $397/1250 min; Anam Starter $12/50 min (5 min/session cap) + $0.16/min, Explorer $49/250 min.
  Generation judge (gpt-4o, 3 axes, ≤500 low-detail frames) ≈ $0.26/row → ≈ $32 per 121-row configuration.

### WS6b HeyGen LiveAvatar (2026-10-17, session 4) — done
- **Result** (`results/nvidia_test.md` Generation section, 121 generation rows): HeyGen **4.16 / 2.33 / 1.52 / 2.74**, TOR 39 % /
  1800 ms. Paired bootstrap vs Tavus CVI: overall +0.12 [−0.12, +0.35] → **no winner**; fluency +0.37 [+0.11, +0.64]
  (survives Holm over 12 comparisons); both HeyGen and Tavus > Anam overall. Table in the results notes. NV cue on
  Laughter/NVB = one smiling row each, rest 0 (same "no nonverbal cue during the user's turn" finding). README updated.
- Vendor `heygen` in `playwright_avatar.py` + `web/avatar.html`: LiveAvatar FULL mode (REST token/start in Python,
  LiveKit join in the page, clip audio published as the mic → A2AV; stock "Helen (Friendly)", gpt-5.4-nano; one stored
  context `${system_prompt}` per key, cached by key fingerprint in `.heygen_context`; agent-speaks-first =
  `avatar.speak_response` kick at t=0). Plan session caps ("maximum allowed (120s)") are absorbed when clip + 15 s
  fits. `session.stopped NO_CREDITS` mid-row → run.json removed + run stops (`agent.quota_hit`).
- Tests: `tests/test_avatar_heygen.py` (23, mocked HTTP + fake page WS + fake agent; mutation-checked).
- Tooling: `scripts/run_avatar_keys.py` rotates HEYGEN_API_KEY/_KEY2/_KEY3 (`--keys K --ignore-credits` for
  overage), re-runs failed starts / no-video rows; `scripts/memguard.py` logs physical footprints and kills runaway
  harness browsers / run processes before the machine runs out of memory.
- Keys: HEYGEN_API_KEY* must be **LiveAvatar** keys (app.liveavatar.com), not HeyGen platform keys (api.heygen.com
  streaming endpoints are gone). FULL = 2 credits/min, ≈ 2.1 credits/row; this run ≈ 260 credits.
- Gotchas: macOS RSS hides compressed memory — use `memguard.footprint_mb`. Both "out of application memory"
  crashes today were a detached `~/.cache/smart-turn-multimodal-quant` `requant2.py --method percentile` job
  (> 20 GB in a minute), not the harness (harness Chrome 0.6–1.3 GB). `pgrep -f "<pattern>"` inside a shell loop
  matches its own command line — use `[p]attern`.
- Scoring: `ovfdb score-timing` + `ovfdb score-generation runs_nv/heygen_a2av --manifest manifest/nvidia_test.jsonl`
  (≈ $30, ≈ 1.6 h serial). **One NVIDIA report** (`results/nvidia_generation.*` merged in, 2026-10-17):
  `ovfdb report runs_nv/gt runs_nv/random runs_nv/gemini_live_av runs_nv/gemini_live_a2a runs_nv/openai_realtime_av
  runs_nv/openai_realtime_a2a runs_nv/tavus_av2av runs_nv/anam_a2av runs_nv/heygen_a2av --manifest
  manifest/nvidia_test.jsonl --per-dynamic --out results/nvidia_test.md`, then re-append the two Notes sections
  (perception, generation) — the report overwrites the file. Sections: Perception (Table 1) and Generation (Table 2).
- `report.write` now leaves generation-only runs (avatars: generation judge axes, no perception axes) out of the
  perception table and names them in its note — they used to show n = 145 with "—" cells (24 dual-bucket clips
  got a timing-only perception row). Test: `test_write_lists_generation_only_runs_in_generation_tables_only`.

### Post video: three avatars on Seamless clips (2026-10-17, session 4)
- NVIDIA clips cannot appear in posts (no redistribution/derivatives), so the three avatars were re-run on 7
  Seamless v1 clips (4 Turn-taking + 3 Verbal Interruption; `runs_v1/post/manifest.jsonl`, runs in
  `runs_v1/post/{gt,heygen_a2av,tavus_av2av,anam_a2av}`, timing scored; ≈ 2.3 clip-minutes per vendor).
- `scripts/avatar_sbs.py`: user (left) | human partner + 3 avatars (2x2) | one event timeline: the user's speech
  (VAD on user.wav — the v1 word alignment can smear a word over silence, e.g. P0222_c00 "Yeah," 7.1–16.9 s),
  then "User stops speaking" and each responder's first onset popping in with its latency; each responder pane
  carries its own speech strip (own spans, user-stop marker, playhead) along its bottom edge. PIL-rendered labels (this ffmpeg lacks drawtext); audio = every voice loudnorm'd to -18 LUFS
  (avatars -3 dB), limited — the lapel mics peak at -30 dB vs TTS at 0 dB; CC BY-NC attribution burned in. Outputs (not in git) in `data/announcement/`:
  `avatars_turn_taking_c02.mp4` (P0223_c02: human +0.5 s, Tavus +2.2, HeyGen +2.3, Anam +3.7) and
  `avatars_turn_taking_c00.mp4` (P0222_c00: human +0.4 s, HeyGen +1.8, Tavus +2.8, Anam +4.3; the user is silent
  after 7.4 s in both clips — nobody talks over anyone).
  Title "Turn-taking latency" (script default `<dynamic> latency`). A frame of c02 is in the README
  (`docs/media/avatars_turn_taking_c02.png`); GitHub does not play repo-hosted mp4s inline, so the video itself is
  linked/attached separately (web-editor upload or a release asset).
- **Redesigned 2026-11-14** (`scripts/avatar_sbs.py`, outputs `data/announcement/avatars_turn_taking_{c02,c00}_v2.mp4`,
  1920x1216). The first version gave every pane its own speech strip on its own scale, so its marks could not line up
  with the timeline. Now: one lane chart (user + each responder) on one time axis with one playhead, the dashed
  "user stops" line and the labelled 1.5 s handoff window; one colour per speaker fixed by vendor (Okabe-Ito, user
  grey) on pane frame, label and lane; latency drawn as a line from the user's stop to the first reply plus a
  "reply after" column that counts up and freezes; responders sorted fastest first in lanes and grid; user captions
  (2 lines max, words capped at 0.8 s against the smeared alignment); text ≥ 20 px for the blog's 960 px width; a
  136 px bottom strip so the browser's play bar covers no data. README still: `docs/media/avatars_turn_taking_c02_v2.png`.
  The c02 video replaces the still on openhri.ai/research/open-videofdb/ (website repo).

### Next (priority order)
1. Tavus CVI on the 105 perception rows (paper Table 1 AV2AV row; ≈ 145 Tavus minutes) — `run_manifest(..., provider='tavus', bucket='perception')`, then `ovfdb score` (perception judge) and add to `results/nvidia_test.md`. Affect-Match offset: try adding an agent-side visual/audio caption (Gemini Flash) to the generation payload and re-judge gt.
2. Second judge (claude) for agreement numbers (`report.agreement`; needs ANTHROPIC_API_KEY).
3. Seamless track items (see below): Verbal Backchanneling decision, laughter bleed fix, top-ups, v1 model runs.
4. Tavus/Anam on the Seamless v1 manifest (same harness; CC-BY-NC clips can be shown in posts).

### Seamless track — state when parked
- **Manifest v0** (`manifest/ovfdb_v0.jsonl`, 118 rows / 110 clips, day-1 + nonverbal): fully run and judged for
  gt / random / gemini_live {av,a2a} / openai_realtime {av,a2a}; tables in `results/v0_summary*.md`. Known
  flaw: day-1 windows were selected using the partner's reaction → human-reference timing 100 % by
  construction (see docs/protocol.md §10).
- **Manifest v1** (`manifest/ovfdb_v1.jsonl`, 60 rows, day-1 only, user-cue-only rules, `ovfdb mine --tag v1`):
  human-reviewed with the annotator page (`ovfdb review`; decisions in `manifest/reviews/ovfdb_v1.jsonl`,
  applied in `manifest/ovfdb_v1_reviewed.jsonl`: 48 accept / 7 reject / 1 unsure / 4 unreviewed). Human
  reference + random run and timed in `runs_v1/` (timing only, no judge):
  Pause 90 % (paper 90 %), Turn-taking 100 % / 360 ms (paper 100 % / 640), Verbal Interruption 71 % / 1052 ms
  (paper 70 % / 960), Verbal Backchanneling 14 % (paper 69 %) — see below. No model runs on v1 yet.
- **Open decisions (user):** (1) Verbal Backchanneling — keep user-only breath slots (human 14 %; at a
  mid-story breath real listeners say "mhm" only 7–9 % of the time over 150 slots) or anchor this one dynamic
  on the partner's actual backchannel as the paper's annotators effectively did (disclose); recommended: anchor.
  (2) keep or drop the 4 unreviewed rows (`review-apply --drop-unreviewed`).
- **To do if resumed:** laughter detector bleed fix (partner's laugh on the user's mic was attributed to the
  user in 2 reviewed clips: keep a laugh only if the user's channel is louder than the partner's over the span);
  top up Laughter-G (6/10), Laughter-P (8/9), Verbal Backchanneling (7/10) with the fixed rules and re-review;
  then model runs on v1 (≈1 h streaming + ≈$1 judge per 4 configs); caption v2 (per-channel transcripts in
  the caption prompt; current captions sometimes swap USER/PARTNER speech); nonverbal day-2 rules also
  condition on the partner (other_speaking_after, b_reply_lag, partner_event, b_stop) — same fix needed.
- Tooling that carries over to NVIDIA: scoring pipeline (payload v2, calibrated), report in project-page
  notation (`--manifest/--rows` filters), `ovfdb review` annotator page (works on any manifest with
  `user_video_path`; needs `partner_file_id/t0/t1` in source_meta only for the partner-words panel).

### Release v0.1.0 (2026-10-16, WS8)
- README rewritten with results; LICENSE (MIT code / CC BY-NC manifests); `ovfdb rebuild` re-cuts clips from a
  manifest; `hf/README.md` dataset card + `scripts/publish_hf.py`; announcement drafts in `docs/announcement.md`.
- **Published 2026-10-16:** GitHub https://github.com/OpenHRIai/OpenVideoFDB (fresh copy of the private working repository,
  tag + release `v0.1.0`), HF dataset
  https://huggingface.co/datasets/OpenHRI/open-videofdb (manifests + card only). LinkedIn / X posts: user, from
  `docs/announcement.md`.
- NVIDIA progress: adapter done; validation smoke test + human reference on the 60 test rows with a partner
  channel match the paper (`results/nvidia_*.md`); random baseline on all 226 test rows done (2.03 overall, 53 %;
  `results/nvidia_test_baselines.md`); **model runs on the 226 test rows not started** (≈1.5 h, ≈$25 API + $3 judge) — first thing after the release.

### NVIDIA track — next steps
1. WS7 (`plans/WS7-nvidia-adapter.md`, `docs/data-sources.md`): load the gated HF dataset → `Sample`s
   (ids pass through; `av_caption` = provided caption; `user_words` from provided ASR or whisper on the user
   audio; `agent_speaks_first` + `system_prompt` as shipped). Human GT = the partner channel as shipped.
2. Run gt / random / gemini_live / openai_realtime on the NVIDIA clips (`ovfdb run <manifest> --out runs_nv/..`),
   score with payload v2, report with `--manifest` — compare with the project page tables directly (same clips,
   same windows, same human reference).
3. Keys: GOOGLE_API_KEY / OPENAI_API_KEY in `.env`; HF token needed for the gated download (HF_TOKEN in `.env`).

## Board
| WS | Status | Session / owner | Last update | Notes / blockers |
|----|--------|-----------------|-------------|------------------|
| WS0 scaffold | done | session 1 | 2026-10-15 | schema, stubs, docs, plans |
| WS1 seamless data | done | agent (session 1) | 2026-10-15 | fetch/movement/trim/to_sample/quality gate; 14 tests incl. network. Movement features absent for all annotated nat/test files (see data-sources.md) |
| WS2 mining | done (day-1 + day-2) | session 2 | 2026-10-16 | manifest v0: 118 rows / 110 clips. Day-1: 60 rows, 10 per (dynamic,bucket) for Pause, VBackch, VInterrupt, Turn-taking, Laughter P+G. Day-2 nonverbal: 58 rows (8 per key, NV Interruption only 2). Caption speaker-swap issue → see HANDOFF item 2 |
| WS3 harness (Gemini Live) | done | agent (session 1) | 2026-10-15 | streamer/recorder/human_gt/random/gemini_live; live smoke OK on `gemini-3.1-flash-live-preview` (AV + a2a), drift < 40 ms, no errors. `scripts/smoke_gemini_live.py` |
| WS4 scoring: ASR + timing | done | agent (session 1) | 2026-10-15 | segments/timing/asr/pipeline; 31 tests; faster-whisper small.en int8 ≈ 8× RT. `timing.json` carries all judge blocks except caption/user words |
| WS5 judge + calibration | done (payload v2 calibrated) | session 2 | 2026-10-16 | rubrics verbatim, judge (gpt-4o/claude/gemini backends), report w/ bootstrap CIs. Payload v2: GT 4.12 vs random 2.70; results/calibration_v2.md. ≈$0.013/row-axis |
| WS6 providers: OpenAI RT, Tavus/Anam/HeyGen, gen judge | **done** (6a, 6b Tavus + Anam + HeyGen on the 121 generation rows, 6c) | session 3 (+ agent for 6c) | 2026-10-17 | `results/nvidia_test.md` (Generation section): gt 4.17/3.30/3.00/3.49 (paper 3.92), random 1.63, **Tavus CVI 3.79/2.30/1.65/2.63** (31 %/1956 ms), **Anam 3.41/1.51/1.26/2.15** (44 %/2092 ms; paper Gemini 2.5+Anam 2.80, 44 %/2840), **HeyGen 4.16/2.33/1.52/2.74** (39 %/1800 ms). Judge `score-generation` (gpt-4o vision, F.6 rubrics, ≈$0.26/row). Harness `playwright_avatar.py` + `web/avatar.html` (`run_manifest(bucket, partner_video_first, shard)`). Not run: Tavus perception rows (Table 1 AV2AV) |
| WS7 NVIDIA adapter + test-split runs | done | session 3 | 2026-10-16 | loader, gt/random, and the 4 API-model configs on all 226 test rows scored + reported: `results/nvidia_test.md`. Generation judge (WS6c) still todo |
| WS10 cue judge | phases 0, 1a done; **phase 1 (visual-only GRU heads) done 2026-11-11, gate 1 met on a fresh hold-out; same heads trained on CANDOR for the second human reference (start cue AUC 0.769 against Seamless 0.725)**; phase 2 (runner, audio branch) next; gaze inputs re-planned 2026-11-14 (separate head / eye / gaze-on-partner, labelled pilot and gate G first, spec §5 phase 2) | sessions 6–7 | 2026-11-14 | `plans/WS10-cue-judge.md`: visual turn-taking predictor as a judge of the agent's own yield/start cues. Phase 1 gate first: visual-only AUC ≥ 0.60 on Seamless test (the R2 oracle gained only +0.016 eager AUC, so this may close with a negative result). Training in `smart-turn-multimodal-private` (R2 tracks on Modal); this repo gets `score/lanes.py`, `score/cues.py`, `score/cue_judge.py`, `score-cues`. **Phase 1a (bid study, §1b) done 2026-10-27** in `smart-turn-multimodal-private`, branch `r2-floor-bids` (4 commits, not pushed), report `docs/r2_floor_bids.md`: listeners bid visibly but late (mouth from −1.6 s, head/gaze motion and blink from −0.9 s; nothing at −2 s); bid effect on the speaker's offset ≈ 0 (+0.003 AUC) and on pauses of any kind ≈ 0 (bid score at chance 0.49–0.52, risk ratio ≈ 1; report §7); face features exist for site V00 only. For WS10: keep h = 0.4 / 1 s, drop h = 4 s; expect measure 3b ≈ 0 |
| WS11 interactive avatar recordings | plan written; **phase 0 (pilot on stored sessions) done 2026-11-17, gate P0 not met; same measures run on people (Seamless) 2026-11-21**; phases 1–4 not started | session 8 | 2026-11-21 | **2026-11-21, people measured the same way** (`scripts/seamless_mouth_lead.py`, 132 Seamless test participants, 408.9 minutes; report section "People, measured the same way"): the estimator reads a mouth lead over sound of 0.07 s on people (95 % interval 0.04–0.10 s), so HeyGen (0.09 s) and Avaturn (0.08 s) are in step and the offset is no longer the blocking problem; people fail the per-side check of gate P0 too (halves agree for 47 of 131), so gate 1's offset test is now per vendor against the human reading and the per-utterance criterion is withdrawn. Mouth half open before the first sound of a turn: people 0.30 s (interval 0.22–0.38 s; 0.10 s before a one-word backchannel), HeyGen 0.12 s and Anam 0.16 s (later than people), Tavus 0.20 s and Avaturn 0.23 s (intervals overlap the human one). Next: phase 1 in the fugubook repo; CANDOR by the same script is open. Earlier text of this cell (2026-11-17): `results/fugubook_pilot.md` (82 sessions, 164 sides, 148.7 side-minutes; `scripts/fugubook_fetch.py`, `scripts/fugubook_pilot.py`, data in `data/fugubook/`). Per-vendor offset: mouth leads sound by 0.09 s (HeyGen) and 0.08 s (Avaturn); Tavus, Anam and single sides not estimable from sessions under a minute. 1.7–2.4 answered turn ends per side-minute with a 5 s answer limit; pauses 0–1.2 per side-minute. First look: avatars' mouths are half open 0.12–0.23 s before the first sound (people: 0.43 s before a turn), not yet measured like for like. `cues.mine_events`: crash on a silent agent fixed, `max_response_s` parameter added. Next: run the same offset and mouth-lead measures on Seamless / CANDOR; phase 1 in the fugubook repo. Earlier text of this row: | `plans/WS11-interactive-collection.md`: collect avatar-to-avatar sessions with fugubook for the cue judge, because `runs_nv` avatars talk to a recording and yield only 11–32 answered turn ends per run. Stored fugubook bucket: 77 sessions, 71 minutes, audio and video 0.4–0.8 s out of step on the one session checked. Plan: 60 sessions of 5 minutes over 4 vendors, about 113 US dollars of rendering; phase 0 is a no-cost pilot on the stored sessions |
| WS8 report + publish | results tables done; README/publish todo | session 2 | 2026-10-16 | results/v0_summary.md (day-1 rows), results/v0_summary_all.md (all 118 rows) |

## Decisions log
- 2026-10-15 — Perception bucket first; generation is a stretch (needs video-out agents).
- 2026-10-15 — Seamless `naturalistic` split only (improvised uses actors).
- 2026-10-15 — ASR: faster-whisper (paper: Parakeet 0.6B v2). Judge: GPT-4o primary (as paper) + Claude second judge for agreement. AV captioner: Gemini Flash (paper: Qwen3.5-397B + Nemotron-Omni).
- 2026-10-15 — Publish manifest only (file_ids + timestamps + labels + prompts/captions) and a re-fetch/trim command; never re-host Seamless media. CC-BY-NC 4.0 allows it, but privacy exposure isn't worth it.
- 2026-10-15 — Clip time origin = first user audio chunk sent to agent.

## Calibration findings
**v2 (2026-10-16, judge payload v2; results/calibration_v2.md):** GT 4.12 vs random 2.70 overall (Flu 4.25/2.55, Flow 4.60/3.40, Ground 3.40/2.30). GT Laughter fluency 2.9 → 4.0 once the caption's swapped speaker labels were neutralised by a caveat + timestamped agent transcript; GT Pause flow 4.2 → 4.6 once wordless VAD spans were labelled non-lexical. Laughter grounding 3.4 ("flat in tone": judge can't hear register). TOR-Align unchanged (GT 100 % / random 35 %).

**v1 (2026-10-16, after VAD-derived segments + tolerances; results/calibration_v1.md):** TOR-Align GT 100 % vs random 35 % (Turn-taking 100/50, VBackch 100/0, Pause 100/80, VInterrupt 100/10). Judge GT 3.70 vs random 2.12 — GT dropped from 3.95 because wordless VAD spans (breaths, "mhm") now appear as agent activity and the judge reads them as talk-over. Laughter GT fluency 2.9: 8/10 captions never mention the laugh; judge penalises listening through a mid-turn laugh and co-construction overlap. Next: payload v2 — explicit cue line from mining, mark backchannel/non-lexical spans in the partition block, user speech state inside the window, punctuated transcript. Rubric text untouched.

**v0 (2026-10-15, ASR-only segments; results/calibration_v0.md):**
- GT overall 4.18 (Flu 4.07 / Flow 4.60 / Ground 3.5 n=4) vs random 2.32 — judge separates. TOR-Align GT 70 % vs random 27.5 %.
- GT Turn-taking 50 %: human onset lands 80–370 ms after our tight window end (whisper onset lag + windows 0.3–1.3 s). Fix: handoff onset tolerance (~0.5 s) in timing.py; min window 1.0 s in mining.
- GT Verbal Backchanneling 40 %: whisper drops non-lexical "mhm"; "Mm-hmm"/"Yeah. Yeah." count as 2 words; 1.04 s > 1.0 s. Fix: agent segments = VAD on agent.wav ∪ ASR words; backchannel tokenisation (hyphenated/repeated token = 1 word); ±0.25 s window tolerance.
- Pause Handling 100 %, Verbal Interruption 90 % on GT — fine.
- Scoring is now per manifest row: `runs/<name>/<clip>/<bucket>/{timing.json,judge.json,judge/}`; summaries use `n_rows`/`rows`. Full calibration (n=20 P rows): GT 3.95 vs random 2.15 overall; see results/calibration_v0.md.
- GT Laughter fluency only 2.60 (paper GT fluency ≈ 4.5) — inspect judge analyses before trusting fluency on Laughter clips.

## Open questions
- OpenAI Realtime: video is item-based (one image per frame, seen at next response), not a continuous stream like Gemini Live; gpt-realtime speaks spontaneously on the first TTS pause while -mini needs the text kick. Report per model.
- Agent replies often run past `clip + tail_s` (default 5 s). Consider `tail_s=8–10` for real runs; agent.wav is truncated to the window by design.
- Recorder uses playback-queue placement (Gemini bursts audio faster than real time); `t_received` of the *first* chunk of a burst is the onset. Document in protocol §8 once calibrated.
- Which provider API keys are available? (fugubook `.env` has TAVUS/ANAM/OPENAI/GOOGLE per survey.)
- NVIDIA access: requested 2026-10-15, pending. Non-blocking.

### 2026-12-01 — G1 replays read and scored (corrects the entry of 2026-11-30)

The model-fit body reader (still in `dualplex/v0/robot/tools/model_fit_reader.py`) has now run on four offline replays of
121 clips (`runs_nv/g1_turn_bend_*`), and the channel map `g1_turn_bend` fed the unchanged cue judges. The client mapping is
eyes only at twice the gain (torso on the partner if and only if the eyes are). Figures and caveats are in the robot
session's notes; these are offline-replay figures, not live-path ones.

## 2026-12-01 — G1 live-path runs read and scored

Three live-path runs of the simulated Unitree G1 (`runs_nv/g1_live_moshi_bidcancel`, `..._notokens`, `g1_live_moshi_base`; 121 sessions each), recorded with `scripts/g1_live_record.py`. Judge trained on CANDOR, bid before a long utterance: 0.967 [0.951, 0.981] with tokens, 0.536 [0.503, 0.571] with the tokens hidden, 0.517 [0.480, 0.555] untuned. Browser recordings have a varying picture rate; the body reader now uses presentation times. Full tables: section 6.9 of `dualplex/action-token-experiments.md`.
