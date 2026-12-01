# WS11 — Interactive avatar recordings for the cue judge (collected with fugubook)

**Depends on:** WS10 (cue judge: `ovfdb/score/lanes.py`, `ovfdb/score/cues.py`, the human references of
`plans/WS10-cue-judge.md` §1b). **Feeds:** WS10 phase 3 (scoring runs). **Est.:** 4–5 working days plus about
5 hours of unattended recording. **Status 2026-11-17:** phase 0 (pilot on the 82 usable stored sessions) done,
report `results/fugubook_pilot.md`; gate P0 not met; phases 1–4 not started. Nothing new recorded.
**2026-11-21:** the same measures run on people (Seamless, `scripts/seamless_mouth_lead.py`): the offset is no
longer the blocking problem and gate 1's offset test is revised (§3, §5).
**Files (this repo):** `ovfdb/data/fugubook.py` (loader), `scripts/fugubook_fetch.py`, `scripts/fugubook_pilot.py`,
`tests/test_fugubook.py`,
`results/fugubook_pilot.md`, `STATUS.md`. **Files (fugubook repository):** listed per phase
below; that repo is the recording harness and keeps its own history.

## 1. Why a new collection

The cue judge scores an agent's own face around its own turn boundaries: the mouth opening before it speaks,
the jaw closing after it stops, the eyes returning to the partner (WS10 spec §3; blog post "Two Faces of a Turn
Exchange"). Two data sets exist and neither is enough.

| data set | what it is | why it falls short |
|---|---|---|
| `runs_nv/{heygen_a2av,anam_a2av,tavus_av2av}` | 121 clips per avatar; the user is a recording | The user never answers the agent, so a turn end that the partner takes up is rare: 27, 32 and 11 per run (count of events), against 150–250 expected. Agent "pauses" have a median length of 2.0, 2.8 and 1.8 s against 0.65 s for the human partner, so many are unanswered turn ends. |
| fugubook's recordings bucket | 77 avatar-to-avatar sessions with video of both sides, recorded 2026-05-23 to 2026-06-11 | Live exchange, but small: 71 minutes in total, median session 54 s; 3–27 answered turn ends per named vendor (count, rough). Audio and video are out of step (§3). |

fugubook is the right harness: two avatars talk to each other live, each side is recorded separately at
1280 × 720 pixels and about 25 frames per second with its own 48 kHz audio, and every vendor runs on the same
speech-to-text → language model → text-to-speech pipeline, so differences in the face come from the vendor's
renderer.

## 2. What the stored sessions tell us (measured 2026-11-16)

Per named vendor, from the stored 8-frames-per-second loudness lanes with `cues.mine_events`. Rough: segments
come from a loudness threshold, not from voice-activity detection.

| vendor | session sides (count) | recorded time (minutes) | onsets per side-minute (count) | answered turn ends per side-minute (count) | pauses per side-minute (count) | median gap to the partner's answer (s) |
|---|---|---|---|---|---|---|
| Avaturn | 24 | 22.3 | 3.1 | 1.2 | 1.2 | 1.62 |
| Tavus | 23 | 20.8 | 2.9 | 0.4 | 0.5 | 2.81 |
| HeyGen | 22 | 20.2 | 3.3 | 0.15 | 1.7 | 2.38 |
| Anam | 7 | 6.3 | 3.7 | 1.0 | 1.3 | 2.62 |

- Onsets are steady at about 3 per side-minute. Answered turn ends are far fewer because the mining rule only
  accepts an answer within 3 s (`MAX_RESPONSE_S`) and the partners here answer after a median 1.6–2.8 s. The rule
  needs a fugubook setting (§5, phase 3).
- The 54 s median length is a setting, not a limit of the vendors: the deployed recorder runs with
  `MAX_SESSION_DURATION=60` (`.github/workflows/deploy-renderer-bridge-gce.yml` line 128). The first 4–8 s of each
  session have audio but no video (session `room_ff6f976fa082`: video starts at 3.96 s and 8.16 s), so short
  sessions waste a tenth of their length.
- 75 further sides are named `agent_a` / `agent_b` or after a role; their vendor is only in the database.
- fugubook's services were running on 2026-11-16. No avatar session has been stored since 2026-06-11; why is
  not known.

## 3. The audio-video offset (the blocking problem)

*Superseded in part by the pilot (2026-11-17, `results/fugubook_pilot.md`): the session described below is not
typical. Per vendor the mouth leads the sound by 0.09 s (HeyGen) and 0.08 s (Avaturn), intervals ± 0.03 s or
less; Tavus and Anam are not pinned down; a single side cannot be estimated from a session under a minute,
except most HeyGen sides. Whether the delay varies inside a session for Tavus, Anam and Avaturn is the open
question for phase 1.*

*Superseded again on 2026-11-21 (report, section "People, measured the same way"): the same estimator on the
132 Seamless test participants reads a mouth lead of 0.07 s (95 % interval 0.04 to 0.10 s). HeyGen and Avaturn
are therefore in step. People fail the per-side and per-utterance consistency checks more often than the
avatars do, so those checks say nothing about a delay that varies. Open: Tavus and Anam, for lack of data.*

The cue measures work at 0.1–0.4 s (mouth half open 0.43 s before a turn; jaw closed 0.3 s after the last
sound). In the one session checked with `ovfdb/score/lanes.py` (`room_ff6f976fa082`), the HeyGen mouth trails
its audio by about 0.8 s (correlation 0.23) and the Tavus mouth leads its audio by about 0.4 s (correlation
0.54). The stored offset estimates, made at 8 frames per second on sessions under a minute, are scattered: 56
of 156 sides sit at the ± 2 s search limit.

Not known: whether the offset is what the vendor delivers, is added by fugubook's relay
(`apps/telephony`, which re-stamps video frames with wall-clock time, `wallclock_video_pts.py`), or is added by
the recorder (`apps/arena-renderer/web/bridge.ts` passes the raw inbound audio track and the video track to one
`MediaRecorder`, with no lip-sync step). The answer decides whether to fix the recording or to correct each
recording afterwards, and whether the offset is itself a finding about the vendor.

## 4. Target size and cost

**Target per vendor:** at least 300 answered turn ends, 300 onsets and 150 pauses (counts of events). For
comparison, the Seamless hold-out that gave the human references has 1,079 turn ends and intervals of ± 0.025
AUC (area under the curve); 300 events give roughly ± 0.05 AUC before allowing for events of one session being
correlated.

**Assumption to check in the pilot:** 2 answered turn ends per side-minute once the rule accepts answers up to
5 s. Then 150 side-minutes per vendor are needed. *Pilot: 1.67 (HeyGen), 2.00 (Tavus), 2.18 (Avaturn) and 2.39
(Anam) per side-minute, so 150 side-minutes give about 250 to 360 answered turn ends. Pauses come at 0 to 1.2 per
side-minute: the target of 150 is out of reach for Tavus, Anam and Avaturn unless the prompts produce them.*

| item | value |
|---|---|
| vendors | 4 (Avaturn, HeyGen, Tavus, Anam) |
| session length | 5 minutes |
| sessions | 60 = 6 mixed vendor pairs × 10 sessions |
| sides per vendor | 30 sides = 150 side-minutes |
| faces per vendor | at least 3 stock avatars, 10 sides each |
| topics | 10 conversation prompts, each used once per pair |
| who speaks first | alternated within each pair |
| recording time | 300 session-minutes; about 5 hours at one session at a time |

Rendering cost at the list prices recorded in fugubook (US dollars per minute of
avatar video; not re-checked against the vendors' sites): HeyGen 0.1266, Tavus 0.3371, Anam 0.196, Avaturn 0.0916.

| vendor | minutes | cost (US dollars) |
|---|---|---|
| HeyGen | 150 | 19.0 |
| Tavus | 150 | 50.6 |
| Anam | 150 | 29.4 |
| Avaturn | 150 | 13.7 |
| **total** | 600 | **112.7** |

Not included: speech-to-text, language-model and text-to-speech usage, the smoke test of phase 1 (about 11 US
dollars), and any plan upgrade. HeyGen's entry plan allows one session at a time and about 2 minutes per session
(fugubook's notes on its providers); 5-minute sessions need a higher plan, or HeyGen sides stay at
2 minutes and get 75 sessions.

## 5. Phases and gates

**Phase 0 — pilot on the stored sessions (0.5 day, no vendor cost). Done 2026-11-17: `results/fugubook_pilot.md`.
Gate P0 not met (halves agree within 0.08 s on 59 % of HeyGen sides, at most 12 % elsewhere).**
- Fetch the per-side videos of the 77 sessions (about 2 GB) to `data/fugubook/raw/<session>/` (git-ignored).
- Track every side with `ovfdb/score/lanes.py`. Estimate the audio-video offset per side from the mouth and the
  loudness of the same file at the video's own frame rate (25 frames per second, not 10), and again in 15 s
  windows to see whether it drifts inside a session.
- Mine events from voice-activity detection on each side's own audio, with the partner's answer limit at 3 s and
  at 5 s.
- Write `results/fugubook_pilot.md`: offset and drift per vendor, event rates per vendor, and a first look at the
  mouth opening before each vendor's first word.
- **Gate P0:** the offset per side is known to ± 0.04 s on at least 80 % of sides. If it cannot be estimated
  (weak mouth-to-audio correlation, as on the HeyGen sample), phase 1 must fix it at the source.

**Phase 1 — make fugubook fit for collection (1–2 days, fugubook repo).**
- *Offset, root cause.* *(2026-11-21: needed only for a vendor whose pooled offset in the smoke test differs
  from the human reading; not for HeyGen or Avaturn on present evidence.)* Log arrival times of each vendor's audio and video frames in `apps/telephony`, and record
  one side a second way: a screen-and-sound capture of the page as a viewer sees it. Comparing the three
  (vendor arrival, bridge recording, viewer capture) says where the offset enters. Fix the recorder or the
  relay if it enters there; if the vendor delivers it, keep it, report it, and correct per recording.
- *Session length.* Raise `MAX_SESSION_DURATION` for the renderer bridge from 60 to 330 s; check each vendor's
  per-session and concurrency limits and the Tavus clean-up job (`apps/telephony/tavus_janitor.py`).
- *Both sides present.* The driver rejects a session in which a side has no video stream (7 of 89 stored
  sessions).
- *Session record.* Write a `session.json` next to each recording: per side the vendor, avatar id, language
  model, voice, endpointing settings, prompt and who spoke first. The loader then needs no database access.
- *Driver.* A script that starts a given list of (side A, side B, prompt) sessions one after another. Today
  the matchmaker pairs agents at random; how to request a specific pair is to be confirmed in the code
  (`apps/matchmaker/matchmaker/pairing.py`, the `session_requests:renderer` channel).
- *Prompts.* Ten everyday topics. Each prompt asks for turns of varied length, from a one-word reaction to
  three sentences, so that short answers, long answers and pauses between sentences all occur.
- *Smoke test.* One 5-minute session per vendor pair: 6 sessions, 30 session-minutes.
- **Gate 1 (on the smoke test):** after correction the audio-video offset is within ± 0.08 s (two video frames)
  and drifts less than 0.04 s per minute; a face is found on at least 95 % of frames; both sides have video for
  at least 95 % of the session; at least 1.5 answered turn ends per side-minute. A vendor that fails is dropped
  from phase 2 and the failure is reported. *Added after the pilot:* at least 1 pause per side-minute, or the
  turn-end-against-pause measures are dropped for that vendor; the partner's answer limit is 5 s.
  *Revised 2026-11-21:* the offset test is made per vendor, not per recording: the vendor's pooled offset
  (mean correlation curve over its sides, interval from resampling sides) lies within 0.05 s of the human
  reading of − 0.07 s, interval included. No per-recording correction and no drift test, because neither can
  be estimated even on people. The per-utterance criterion of 2026-11-17 (70 % of utterances within 0.08 s of
  the side's median) is withdrawn: people reach 23 %.

**Phase 2 — collection (about 5 hours unattended, fugubook).** The 60 sessions of §4, in an order that mixes
pairs so that an outage hits all vendors alike. After every tenth session the driver checks gate 1's numbers on
what was recorded and stops if a vendor has failed three sessions in a row.

**Phase 3 — into OpenVideoFDB (1–2 days, this repo).**
- `scripts/fugubook_fetch.py`: copy sessions from the bucket to `data/fugubook/raw/`.
- `ovfdb/data/fugubook.py`: one `Sample` and one `AgentRun` per side, with the other side as the user
  (`user_audio_path`, `user_video_path` = the partner's files). Clip id `<session id>_a` / `_b`. Times in seconds
  from the first audio sample of the session; audio converted to 16 kHz mono. No new representation.
- Events: voice-activity detection per side, turn ends and pauses re-timed on audible speech (the rule of WS10
  spec §1b, version 2, to be ported from the private repo), the partner's answer limit as chosen in phase 0.
  The crash of `cues.mine_events` on a side with no real speech is fixed first, with a test.
- Lanes at 10 frames per second for every side, offset-corrected.
- **Acceptance:** `uv run pytest tests/test_fugubook.py` passes on a synthetic two-sided session; a table of
  events per vendor meets §4's targets or says by how much it misses; WS10 phase 3 can call the cue metrics on
  the loaded runs without special cases.

**Phase 4 — a person as the partner (optional, later).** The benchmark's real case is an agent meeting a human.
fugubook's preview page lets a signed-in user talk to one agent in the browser; whether it can record is not
checked. If it can be made to, 10 minutes per vendor with the maintainer as the partner gives a small set where
the partner answers at human speed (median 0.84 s between people in the blog's data, against 1.6–2.8 s here)
and the avatar can be seen reacting to a real face. Stays private: it contains the maintainer's face and voice.

## 6. What this collection can and cannot show

- **Can:** how each vendor's renderer moves the face around real turn boundaries, on equal footing, because
  the words, the voice and the timing come from one shared pipeline.
- **Cannot:** how the vendors' own conversational products behave. Tavus here only renders a face for
  fugubook's pipeline; `runs_nv/tavus_av2av` used Tavus's full product. Results must name which is meant.
- **Cannot:** anything about reacting to a face. Only audio passes between the two sides.
- **Timing is not human:** the partner answers after the endpointing delay of the shared pipeline. Measures
  locked to the agent's own first word or last sound are unaffected; anything that depends on the gap is.
- **Publishing:** scores can be published. Whether frames or clips of vendor avatars can be shown is not
  checked against the vendors' terms.

## 7. Open decisions (the maintainer's)

1. Budget: about 113 US dollars of rendering plus pipeline usage, and a HeyGen plan that allows 5-minute
   sessions, or 2-minute HeyGen sessions.
2. Which stock avatars per vendor (at least 3 each).
3. Same-vendor pairs: left out above because they need two simultaneous sessions on one vendor account.
4. Phase 4 (a person as the partner): now, later or not at all.
