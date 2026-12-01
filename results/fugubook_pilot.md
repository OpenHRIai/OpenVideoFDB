# WS11 phase 0 — pilot on the stored fugubook sessions (2026-11-17; people measured the same way 2026-11-21)

Plan: `plans/WS11-interactive-collection.md` §5. Scripts: `scripts/fugubook_fetch.py`, `scripts/fugubook_pilot.py`
(`prep`, then `analyse`; every avatar table below is printed by `analyse`). Data: `data/fugubook/` (git-ignored).
The human rows come from `scripts/seamless_mouth_lead.py`, which runs the same functions on the 132 Seamless
test participants; see "People, measured the same way".

## Summary

- **Gate P0 is not met, and it was the wrong test.** The audio-video offset of a single side cannot be
  estimated to ± 0.04 s, except for most HeyGen sides. People fail the same check (47 of 131 participants pass,
  with a median 67 s of speech each), although their recordings have no delay to find. The check measures how
  noisy the estimate is, not whether sound and picture are in step.
- **Per vendor, sound and picture are in step where it can be measured:** the mouth leads the sound by 0.09 s
  for HeyGen and by 0.08 s for Avaturn, both with intervals of ± 0.03 s or less. The same estimator on people
  gives 0.07 s (95 % interval 0.04 to 0.10 s), so that lead is how speech looks, not a recording error. For
  Tavus and Anam the estimate is not stable. The first session checked on 2026-11-16 (0.4–0.8 s out of step)
  was not typical; see "Correction".
- **The plan's event-rate assumption holds:** 1.7 to 2.4 answered turn ends per side-minute when the partner's
  answer may come up to 5 s later.
- **Pauses are scarce:** 0 to 1.2 per side-minute for the named vendors. The plan's target of 150 pauses per
  vendor will not be reached by recording more of the same; the prompts have to produce them.
- **The mouth before speaking, like for like:** every vendor's mouth is half open 0.12 to 0.23 s before its
  first sound. People, measured with the same script, are half open 0.30 s before the first sound of a turn
  (95 % interval 0.22 to 0.38 s) and 0.10 s before a one-word "yeah". HeyGen (0.12 s) and Anam (0.16 s) open
  later than people, with intervals that do not overlap the human one; Tavus (0.20 s) and Avaturn (0.23 s) are
  0.07 to 0.10 s later, and their intervals overlap it.

## Data

89 session folders in fugubook's recordings bucket have files for both sides. In 7 of them a side has sound but
no video stream, which leaves 82 sessions, 164 sides and 148.7 side-minutes. Vendors are read from the agent
name in the stored lane files; 87 sides carry no vendor name (`agent_a` / `agent_b`, role names, or no lane
file) and are reported as "unnamed". Most of those come from the earlier recorder and are not comparable.

Per side: the face is tracked with `ovfdb/score/lanes.py` at 25 frames per second with each frame's own
time stamp; the side's audio is converted to 16 kHz; speech regions come from Silero voice-activity detection
and words from faster-whisper (`small.en`). A face was found on a median 100 % of frames for every vendor.

## Audio-video offset

Method: the mouth opening (inner-lip gap divided by the distance between the eyes) and the loudness of the
side's own audio are put on a 100 Hz grid and correlated at lags of − 1.5 to + 1.5 s over the side's speech.
The offset is the lag of the highest correlation. **Positive = the mouth trails the sound; negative = the
mouth leads the sound.**

### One estimate per side

| vendor | sides (count) | offset estimated (count) | median offset (s) | 10th–90th percentile of offset (s) | median correlation at the peak | halves agree within 0.08 s (count) | median absolute half difference (s) | mouth and jaw estimates agree within 0.08 s (count) |
|---|---|---|---|---|---|---|---|---|
| Tavus | 24 | 21 | −0.05 | −0.20 to +1.17 | 0.37 | 2 of 16 | 0.46 | 11 of 21 |
| HeyGen | 22 | 22 | −0.09 | −0.13 to +0.03 | 0.50 | 13 of 22 | 0.06 | 19 of 22 |
| Anam | 7 | 6 | +0.16 | −0.74 to +0.93 | 0.25 | 0 of 6 | 1.03 | 1 of 6 |
| Avaturn | 24 | 24 | −0.06 | −0.15 to +0.93 | 0.29 | 1 of 23 | 0.43 | 16 of 24 |
| unnamed | 87 | 73 | −0.04 | −1.16 to +0.91 | 0.32 | 12 of 55 | 0.26 | 40 of 73 |

"Halves agree" compares the estimate from the first half of a side's speech with the one from the second
half. "Mouth and jaw" compares two mouth measures (inner-lip gap, `jawOpen` blendshape) on the whole session.
An estimate needs at least 5 s of speech; sides with less have none.

**Gate P0** asked for the offset of a side to be known to ± 0.04 s on at least 80 % of sides, read here as the
two halves agreeing within 0.08 s. That holds for 13 of 22 HeyGen sides (59 %) and for at most 12 % of the
sides of any other vendor. Not met.

### Is the offset constant inside a session?

| vendor | utterances of 2 s or more (count) | within 0.08 s of their side's median (share of utterances) | median spread inside a side (median absolute deviation, s) | sides with spread under 0.05 s (count) | sides with a video frame gap over 0.2 s (count) | longest frame gap, worst side (s) |
|---|---|---|---|---|---|---|
| Tavus | 29 | 0.38 | 0.34 | 2 of 9 | 18 of 24 | 0.48 |
| HeyGen | 68 | 0.75 | 0.03 | 11 of 18 | 3 of 22 | 0.23 |
| Anam | 19 | 0.05 | 0.36 | 0 of 5 | 2 of 7 | 0.22 |
| Avaturn | 61 | 0.33 | 0.27 | 2 of 18 | 6 of 24 | 0.64 |
| unnamed | 202 | 0.37 | 0.12 | 9 of 46 | 65 of 87 | 10.64 |

HeyGen's offset is steady from utterance to utterance (spread 0.03 s). For the others, estimates from single
utterances scatter by about 0.3 s. Two readings fit this and the pilot cannot tell them apart: the estimate
from 2 to 6 s of speech is too noisy for these vendors (their mouth follows the sound less closely:
correlation 0.25 to 0.37 against 0.50 for HeyGen), or the delay between sound and picture really changes
inside a session. Long freezes are not the cause: named-vendor videos have no frame gap over 0.64 s, and
for the median side of each vendor 0.7 % or less of the video lies inside gaps over 0.2 s.

### One estimate per vendor

Averaging the correlation curves of all sides of a vendor before taking the peak. Intervals are 95 %
percentile intervals from resampling whole sides 1,000 times.

| vendor | sides (count) | offset (s) | 95 % interval (s) | correlation at the peak |
|---|---|---|---|---|
| Tavus | 21 | −0.04 | −0.14 to +1.10 | 0.27 |
| HeyGen | 22 | −0.09 | −0.11 to −0.08 | 0.46 |
| Anam | 6 | −0.11 | −0.25 to +1.50 | 0.15 |
| Avaturn | 24 | −0.08 | −0.11 to −0.05 | 0.25 |
| unnamed | 73 | −0.04 | −0.06 to +0.01 | 0.23 |

HeyGen and Avaturn are pinned down: the mouth leads the sound by 0.08 to 0.09 s. The same estimator on people
reads − 0.07 s (95 % interval − 0.10 to − 0.04 s; see "People, measured the same way"), so a lead of that size
is what "in step" looks like, and the two vendors are within 0.02 s of it.
Tavus and Anam are not pinned down: a second peak near + 1.1 to + 1.5 s wins in part of the resamples.

### mp4 against the original webm

For 6 sessions with both containers (12 sides) the same analysis was run on the `.webm` the recorder wrote
and on the `.mp4` converted from it. Where an offset could be estimated the two agree within 0.01 s on 7 of
8 sides; the eighth is an unnamed side with a weak, unstable estimate (−0.01 against −0.14 s). The conversion
does not shift sound against picture, so the `.mp4` files are safe to use.

### Correction to the plan's first reading

`plans/WS11-interactive-collection.md` §3 reported, from session `room_ff6f976fa082` alone, a HeyGen mouth
0.8 s behind its sound and a Tavus mouth 0.4 s ahead. With all sessions: that HeyGen side is an outlier
(+ 0.67 s here; the vendor's 10th–90th percentile range is − 0.13 to + 0.03 s), and that Tavus side has only
5.6 s of speech, too little for any estimate. The offsets stored in fugubook's own lane files (56 of 156 at
the ± 2 s limit) come from an estimator at 8 frames per second and should not be used.

## Events

Rules of `ovfdb/score/cues.py` (`mine_events`) with each side as the agent and the other side as its partner.
"Answered turn end": the side stops after at least 1 s of speech and the partner starts a real utterance within
the limit. "Pause": the side resumes first, within 5 s. "Onset": the side starts a real utterance after at
least 1 s without one.

| vendor | recorded time (side-minutes) | onsets (count) | answered turn ends, answer within 3 s (count) | answered turn ends, answer within 5 s (count) | answered turn ends per side-minute at 5 s (count) | pauses (count) | pauses per side-minute (count) | median gap to the partner's answer (s) | median pause (s) |
|---|---|---|---|---|---|---|---|---|---|
| Tavus | 21.5 | 62 | 10 | 43 | 2.00 | 7 | 0.33 | 3.53 | 0.58 |
| HeyGen | 19.7 | 62 | 3 | 33 | 1.67 | 24 | 1.22 | 4.33 | 0.76 |
| Anam | 6.3 | 22 | 7 | 15 | 2.39 | 0 | 0.00 | 3.14 | – |
| Avaturn | 21.5 | 71 | 32 | 47 | 2.18 | 6 | 0.28 | 2.12 | 0.65 |
| unnamed | 79.7 | 317 | 32 | 69 | 0.87 | 224 | 2.81 | 3.08 | 0.87 |

- The partner answers after a median 2.1 to 4.3 s, so the 3 s limit used for human data loses most turn ends
  and 5 s is the working value for these recordings.
- At 150 side-minutes per vendor (the plan's size) this rate gives about 300 answered turn ends for Tavus, 250
  for HeyGen, 360 for Anam and 330 for Avaturn.
- At the same size pauses would number about 50 for Tavus, 180 for HeyGen, none for Anam and 40 for Avaturn,
  against a target of 150.

## The mouth before the first sound (first look)

For every onset, the mouth opening from 2 s before to 0.5 s after the first sound, minus its level 2.0 to 1.5 s
before. The half-open time is the last moment before the first sound at which the mean curve is at or below
half its value at the first sound (the blog's measure). Intervals: 95 %, resampling whole sides 1,000 times.

| vendor | onsets (count) | half open before the first sound, as recorded (s) | 95 % interval (s) | same with the vendor's offset removed (s) | 95 % interval (s) | opening at the first sound (inner-lip gap / eye distance) | opening 0.3 s before (same unit) |
|---|---|---|---|---|---|---|---|
| Tavus | 61 | −0.20 | −0.29 to −0.15 | −0.17 | −1.25 to −0.10 | 0.081 | 0.026 |
| HeyGen | 62 | −0.12 | −0.17 to −0.09 | −0.10 | −0.17 to −0.07 | 0.088 | 0.010 |
| Anam | 22 | −0.16 | −0.22 to −0.10 | −0.06 | −1.58 to −0.02 | 0.079 | 0.006 |
| Avaturn | 71 | −0.23 | −0.27 to −0.19 | −0.16 | −0.21 to −0.12 | 0.142 | 0.034 |
| unnamed | 301 | −0.21 | −0.26 to −0.09 | −0.18 | −0.25 to −0.08 | 0.041 | 0.008 |

The "as recorded" column is the one to read: people show the same 0.07 s lead of mouth over sound, so it is
natural articulation and removing it is wrong. The human rows for this table are in the next section.
*Earlier reading (2026-11-17), superseded:* against the blog's − 0.43 s every vendor's mouth seemed to open
0.2 to 0.3 s later than a person's before a turn. Measured the same way people read − 0.30 s, so the gap is
0.07 to 0.18 s.

## People, measured the same way (added 2026-11-21)

`scripts/seamless_mouth_lead.py` runs the functions of `scripts/fugubook_pilot.py` on the Seamless test split:
132 participants in 66 conversations (people in the same room), 408.9 minutes, face tracked at 25 frames per
second (found on a median 100 % of frames); tracking failed for none, and 131 have enough speech for an offset. Events are mined twice: from Silero voice-activity
regions and faster-whisper words, as for the avatars, and from the voice-activity regions and word timings
that Meta ships with the dataset. Intervals: 95 %, resampling whole conversations 1,000 times.

### Audio-video offset of people

| who | sides (count) | offset from the pooled correlation (s) | 95 % interval (s) | correlation at the peak |
|---|---|---|---|---|
| people (Seamless) | 131 | −0.07 | −0.10 to −0.04 | 0.15 |
| HeyGen | 22 | −0.09 | −0.11 to −0.08 | 0.46 |
| Avaturn | 24 | −0.08 | −0.11 to −0.05 | 0.25 |
| Tavus | 21 | −0.04 | −0.14 to +1.10 | 0.27 |
| Anam | 6 | −0.11 | −0.25 to +1.50 | 0.15 |

Negative = the mouth leads the sound. A camera and a microphone in one room have no delay to speak of, so
− 0.07 s is the estimator's reading of "in step". HeyGen and Avaturn read the same within 0.02 s.

### The per-side checks, applied to people

| who | median speech per side (s) | median correlation at the peak | two halves agree within 0.08 s (sides) | median absolute half difference (s) | mouth and jaw estimates agree within 0.08 s (sides) | utterances within 0.08 s of their side's median (share of utterances) | median spread inside a side (median absolute deviation, s) |
|---|---|---|---|---|---|---|---|
| people (Seamless) | 67 | 0.19 | 47 of 131 | 0.42 | 82 of 131 | 0.23 (1,340 utterances) | 0.51 |
| HeyGen | under 60 | 0.50 | 13 of 22 | 0.06 | 19 of 22 | 0.75 (68 utterances) | 0.03 |
| Tavus | under 60 | 0.37 | 2 of 16 | 0.46 | 11 of 21 | 0.38 (29 utterances) | 0.34 |
| Avaturn | under 60 | 0.29 | 1 of 23 | 0.43 | 16 of 24 | 0.33 (61 utterances) | 0.27 |
| Anam | under 60 | 0.25 | 0 of 6 | 1.03 | 1 of 6 | 0.05 (19 utterances) | 0.36 |

("Under 60" = the whole session is shorter than 60 s; speech per side was not tabulated for the avatars.)

- People fail gate P0's check: the two halves agree for 47 of 131 participants (36 %), and no better with
  more speech (12 of 35 participants with under 45 s of speech, 21 of 54 with 45 to 90 s, 14 of 42 with over
  90 s). Longer sessions would not have made the per-side estimate work.
- Single utterances of people scatter more (spread 0.51 s) than those of any vendor (0.03 to 0.36 s). A person's
  mouth follows loudness less closely than a rendered mouth does (correlation 0.19 against 0.25 to 0.50). The
  scatter seen for Tavus, Anam and Avaturn is therefore what a noisy estimate gives and is no evidence that
  their delay changes inside a session.
- What remains below the human level: the halves check for Tavus (2 of 16), Avaturn (1 of 23) and Anam (0 of 6)
  against 12 of 35 for people with a similar amount of speech. With 6 to 23 sides per vendor this is weak, and
  it is left to the smoke test of phase 1.

### The mouth before the first sound, people and avatars

Same measure as the table above. "Turn": an onset of `mine_events` (a real utterance after at least 1 s
without one). "Backchannel": a one-word reaction ("yeah", "mhm") under 1 s with no own sound in the second
before it. All values as recorded.

| who | events from | kind | events (count) | half open before the first sound (s) | 95 % interval (s) | opening at the first sound (inner-lip gap / eye distance) |
|---|---|---|---|---|---|---|
| people (Seamless) | Silero + whisper | turn | 1,593 | −0.30 | −0.38 to −0.22 | 0.025 |
| people (Seamless) | shipped with the dataset | turn | 1,670 | −0.31 | −0.43 to −0.23 | 0.021 |
| people (Seamless) | Silero + whisper | backchannel | 353 | −0.10 | −0.26 to −0.06 | 0.017 |
| people (Seamless) | shipped with the dataset | backchannel | 478 | −0.10 | −0.15 to −0.06 | 0.023 |
| Tavus | Silero + whisper | turn | 61 | −0.20 | −0.29 to −0.15 | 0.081 |
| HeyGen | Silero + whisper | turn | 62 | −0.12 | −0.17 to −0.09 | 0.088 |
| Anam | Silero + whisper | turn | 22 | −0.16 | −0.22 to −0.10 | 0.079 |
| Avaturn | Silero + whisper | turn | 71 | −0.23 | −0.27 to −0.19 | 0.142 |

- The two event sources agree for people (− 0.30 and − 0.31 s), so the choice of voice-activity detector does
  not move the result.
- The blog's − 0.43 s before a turn becomes − 0.30 s here; its − 0.10 s before a backchannel is reproduced. The
  blog measured at 10 frames per second with the turn starts of the private repository; this script uses 25
  frames per second and every onset after 1 s of own silence. Which of the two differences moves the turn
  value was not isolated. Comparisons with avatars use − 0.30 s.
- HeyGen (− 0.12 s) and Anam (− 0.16 s) open later than people, and their intervals do not overlap the human
  interval; HeyGen's timing is that of a person's one-word reaction. Tavus (− 0.20 s) and Avaturn (− 0.23 s)
  are 0.10 and 0.07 s later than people with overlapping intervals; 61 and 71 onsets cannot settle it.
- Avatars open three to six times wider at the first sound (0.079 to 0.142 against 0.021 to 0.025, same unit).
  Part of that may be the averaging: a person's first sound is located less exactly, which flattens the mean
  curve. Not tested.

## Limits

- **Like for like with Seamless only.** People in the same room; the video-call reference (CANDOR) has not been
  run through this script. The difference between an avatar's and people's half-open time has no interval
  of its own; only overlap of the two intervals is reported.
- **The offset is unresolved for Tavus and Anam.** A per-side offset cannot be had from this estimator for
  anyone, people included.
- **Anam has 7 sides** (6.3 side-minutes); its rows are indicative only.
- **Short sessions:** median 54 s, of which the first 0.9 s (Avaturn) to 6.2 s (Tavus) have sound but no picture.
- **One renderer setting per vendor**, a handful of stock faces, and both parties are avatars.

## What this changes in the plan

1. *(Revised 2026-11-21.)* The offset is no longer the blocking problem. HeyGen and Avaturn read as people
   do. Phase 1 only has to pin down Tavus and Anam, and the smoke test's 30 side-minutes per vendor should do
   that with the pooled estimate; time stamps at the source are needed only if a vendor then reads differently
   from people.
2. *(Revised 2026-11-21.)* The offset test of gate 1 becomes: the vendor's pooled offset, with its interval,
   lies within 0.05 s of the human reading of − 0.07 s. The per-utterance criterion added on 2026-11-17 (70 %
   of utterances within 0.08 s of the side's median) is withdrawn: people reach 23 %. No per-recording
   correction is applied.
3. The partner's answer limit for these recordings is 5 s.
4. Prompts must be tested for pauses in the smoke test; gate 1 adds at least 1 pause per side-minute, or the
   turn-end-against-pause measures are dropped for that vendor.
5. The driver must check that both sides have a video stream (7 of 89 stored sessions lack one).
6. Done for Seamless on 2026-11-21 (section "People, measured the same way"). CANDOR (video calls) is open.
7. The mouth lead is a usable judge measure on these recordings: human reference − 0.30 s (interval − 0.38 to
   − 0.22 s) by this script, and 150 side-minutes per vendor would give about 430 to 520 onsets per vendor
   against 22 to 71 now.
