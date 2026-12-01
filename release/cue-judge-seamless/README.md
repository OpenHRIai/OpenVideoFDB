---
license: cc-by-nc-4.0
datasets:
  - facebook/seamless-interaction
tags:
  - turn-taking
  - conversational-ai
  - full-duplex
  - evaluation
  - nonverbal-behavior
library_name: numpy
---

# OpenVideoFDB cue judge, trained on Seamless Interaction

**Licence.** CC BY-NC 4.0, the licence of the training data (Seamless Interaction, Meta). Non-commercial use only.
The files hold network weights only and no recordings.

**Description and results.** [Do the face and body show the turn coming? Cue signalling, a new dimension for
OpenVideoFDB](https://openhri.ai/research/cue-signalling/) (OpenHRI, 2026). Code:
[OpenVideoFDB](https://github.com/OpenHRIai/OpenVideoFDB).

## What the judge does

The cue judge scores whether a party's face shows its turn-taking intentions in a two-party conversation. It reads
only that party's video, through a face tracker (MediaPipe Face Landmarker, 10 frames per second), and the two
parties' audio to place the moments. It reads nothing from an agent's internal state. It answers five questions:

| Key in the file | Question | True events | Non-events | Face window read |
|---|---|---|---|---|
| `start` | Bid before a long utterance | first sound of an utterance of at least 1 s | listening moments of the same clip at the same time since the party's last speech | 3 s ending 0.4 s before the first sound |
| `start_short` | Bid before a short utterance | first sound of an utterance under 1 s | the same | the same |
| `sp-0.3` | Turn end against pause, before the stop | last sound of an utterance after which the other party speaks next within 2 s | last sound of an utterance after which the same party resumes first within 2 s | 2 s ending 0.3 s before the last sound |
| `sp+0.3` | Turn end against pause, in the silence | the same | the same | 2 s ending 0.3 s after the last sound |
| `endmid` | Turn end against mid-turn | turn ends of utterances of at least 2.3 s | moments at least 2.3 s into an utterance with at least 1 s still to come | 2 s ending 0.3 s before the last sound |

A **bid** is the visible cue a party shows ahead of the first sound of its own utterance. An **utterance** joins
voiced regions of one party that are closer together than 0.64 s. The score of a party on a question is the AUC
(area under the receiver operating characteristic curve): the probability that the judge gives a randomly chosen
true event of the party a higher value than a randomly chosen non-event of the same party. 0.5 means the face
shows nothing a viewer could use; 1.0 is perfect. The score compares a party with itself and does not reward a
face for looking human in general. The full definition is section 11 of `docs/protocol.md` of OpenVideoFDB.

## Files

Each file holds, per question, three small recurrent networks (one GRU layer of 32 to 128 units) whose outputs are
averaged, the fixed scale of every input column, and metadata (training corpus, licence text, selection and
hold-out results).

| File | Inputs | For |
|---|---|---|
| `cue_judge_seamless_avatar4_v2.npz` | 21 columns: head angles and their change, gaze relative to the partner and its change, angle between the gaze or the head and the partner, mouth opening, blinks | faces (the default) |
| `cue_judge_seamless_gaze4_v2.npz` | 16 columns: the same without mouth opening and blinks | bodies with a head and eyes and no readable mouth |
| `cue_judge_seamless_head3_v2.npz` | 8 columns: head angles, their change, head movement, angle between the head and the partner | bodies with a head direction only |

`SHA256SUMS` lists the checksums.

## Use

```bash
hf download OpenHRI/cue-judge-seamless --local-dir data/models
```

```bash
pip install "ovfdb[lanes] @ git+https://github.com/OpenHRIai/OpenVideoFDB"
ovfdb score-cues <run folder> --judge cue_judge_seamless_avatar4_v2.npz
```

```python
from pathlib import Path

from ovfdb.schema import Segment
from ovfdb.score import cue_judge, lanes, vad

judge = cue_judge.Judge.load("cue_judge_seamless_avatar4_v2.npz")
lanes.extract(Path("agent.mp4"), Path("lanes"), sync=False)   # face track at 10 frames per second
face, _ = lanes.load(Path("lanes"))
speech = lambda wav: [Segment(start=a, end=b) for a, b in vad.detect(wav).regions]
questions = cue_judge.score_track(face, speech("agent.wav"), speech("user.wav"), judge)
print(cue_judge.summarise([questions], judge))             # AUC per question with a 95 % interval
```

Loading and scoring need numpy only; the face tracker needs MediaPipe.

## Training data

867 conversations of Seamless Interaction (naturalistic two-person conversations recorded in a studio, in English)
for training and 81 (the corpus's dev split) for selection of the network size and stopping point, labelled with
the event rules above. Face tracks were extracted with MediaPipe.

## Results

AUC with 95 % interval. **Hold-out**: 200 train-split conversations that took no part in training or selection,
scored once on 2026-11-30 (interval from resampling conversations, 2,000 draws; 1,704 to 5,223 true events and
1,699 to 5,223 non-events per question). **Control**: the same moments read from the face of a participant of
another conversation. **People of other clips**: the 202 people on video in the 121 clips of the NVIDIA VideoFDB
test set, a different corpus (interval from resampling clips; 44 to 238 true events per question).

| Question | Hold-out, 21 columns | Control | Hold-out, 16 columns | Hold-out, 8 columns | People of other clips, 21 columns |
| --- | --- | --- | --- | --- | --- |
| Bid before a long utterance | 0.723 [0.707, 0.739] | 0.502 | 0.666 [0.650, 0.682] | 0.626 [0.611, 0.642] | 0.74 [0.69, 0.79] |
| Bid before a short utterance | 0.611 [0.594, 0.629] | 0.500 | 0.582 [0.565, 0.599] | 0.569 [0.551, 0.586] | 0.61 [0.55, 0.66] |
| Turn end against pause, before the stop | 0.755 [0.735, 0.776] | 0.513 | 0.741 [0.722, 0.761] | 0.672 [0.650, 0.695] | 0.81 [0.76, 0.86] |
| Turn end against pause, in the silence | 0.782 [0.763, 0.803] | 0.511 | 0.768 [0.747, 0.789] | 0.691 [0.669, 0.713] | 0.81 [0.75, 0.87] |
| Turn end against mid-turn | 0.652 [0.632, 0.674] | 0.488 | 0.630 [0.607, 0.654] | 0.584 [0.564, 0.604] | 0.75 [0.65, 0.84] |

## Limitations

- **Not validated against human raters.** The judge shows that the information is in the face track. No study has
  asked people to watch the same moments, so it is not shown that viewers perceive these cues, nor that a higher
  score looks more natural or is preferred.
- **Made for faces.** A body without a face the tracker finds needs its own reader of joint angles from video
  and a table that fills the judge's inputs from them (`ovfdb/score/body_map.py` in OpenVideoFDB). OpenVideoFDB
  includes a prototype reader for the Unitree G1 (`ovfdb/score/body_reader.py`); it is not part of this release.
- **Bids followed by speech only.** A bid that is not followed by an utterance is not an event.
- **Vertical gaze is weak.** The tracker's vertical gaze has about a third of its horizontal sensitivity. Gaze is
  head angle plus eye angle in the head, asin(3.2 × iris offset); the factor 3.2 was fitted on the Columbia Gaze
  Data Set (56 people; median horizontal error 2.9 degrees), which is made available for non-commercial use. The
  head-only file does not use it.
- **Audio-video lag changes the score.** Events are timed on the audio and the face is read from the video.
- **English conversations between adults on a video call or in a studio.** Other languages, cultures and settings
  were not tested.
- **The hold-out conversations were not untouched.** Earlier networks with other inputs and event rules were scored
  on them twice before the single scoring reported here; no choice about these files was made on them.

## Intended use

Evaluation of conversational agents (avatars, robots with a face) and research on turn-taking. Not intended for,
and not to be used for, identifying people, assessing individuals, or any decision about a person.
