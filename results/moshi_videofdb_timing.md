# Moshi as an audio-only agent on the NVIDIA test split: timing

This note reports the deterministic timing metrics of VideoFDB (`docs/protocol.md`, timing section) for two
versions of Moshi, a full-duplex speech model (Kyutai; it listens and speaks at the same time in steps of 80 ms).
No rubric was judged and no video was produced or read.

**Terms.** TOR-Alignment (takeover-rate alignment): the share of timed rows on which the agent took or left the
floor as the row's timing class expects, in per cent. Latency: the time from the cue to the agent's response, in
milliseconds, median over the rows that have one. Brackets: 95 % interval from resampling rows (2,000 draws).

**Agents.**
- *Untuned Moshi*: the released `kyutai/moshiko-pytorch-bf16`.
- *Bid-and-cancel Moshi*: the same model fine-tuned to emit tokens that announce its own speech 640 ms ahead and a
  token that withdraws an announcement (model `lead8-drop0-human-cancel` of the action-token experiments).

**Path.** Offline stepped replay on Modal (`scripts/moshi_videofdb_modal.py`): each clip's user audio is fed to
the model one 80 ms step at a time, and the audio the model emits at a step is placed at that step's time. This
is model time. It leaves out the computing and network delay of a served model (the model computed a step in 31
to 48 ms here), so the latencies are lower bounds for a live deployment. Not the real-time harness.

**Conditions that differ from the other agents.** Moshi accepts no text prompt, so the clip's system prompt was
not used. One sampling seed (9000), default sampling temperatures. 202 distinct clips, 226 rows; 54 generation
rows and 67 perception rows carry a timing class.

**Reproduce.** `uv run --with modal python scripts/moshi_videofdb_modal.py --model base --out runs_nv/moshi_base_a2a`
(and `--model lead8-drop0-human-cancel --out runs_nv/moshi_human_cancel_a2a`), then
`ovfdb score-timing <run> --manifest manifest/nvidia_test.jsonl` and `uv run python scripts/moshi_videofdb_report.py`.
Raw outputs: per clip `agent.wav`, `tokens.npy` (the model's text token and 8 audio tokens per step), `timing.json`;
all figures of this note in `runs/moshi_videofdb/timing_comparison.json`.

## 1. Generation rows (54 timed rows)

All agents below were scored by this repository's scorer on the same rows.

| Agent | TOR-Alignment, % | Median latency, ms (rows with a latency) |
|---|---|---|
| Random partner (another clip's human) | 31.5 [18.5, 44.4] | 0 (25) |
| Untuned Moshi | 42.6 [29.6, 55.6] | 708 [108, 2228] (24) |
| Bid-and-cancel Moshi | 27.8 [16.7, 38.9] | 716 [4, 2836] (15) |
| Gemini 3.1 Flash Live, audio only | 46.3 [33.3, 59.3] | 1180 [1044, 1460] (27) |
| OpenAI gpt-realtime, audio only | 42.6 [29.6, 55.6] | 1108 [628, 1796] (31) |
| Tavus CVI (cascaded avatar) | 31.5 [20.4, 44.4] | 1956 [1712, 2276] (26) |
| Anam (cascaded avatar) | 44.4 [31.5, 57.4] | 2092 [1372, 4348] (31) |
| HeyGen LiveAvatar (cascaded avatar) | 38.9 [25.9, 51.9] | 1800 [1224, 2112] (28) |

Bid-and-cancel Moshi minus untuned Moshi on the same rows: −14.8 percentage points [−27.8, −3.7].

By dynamic (TOR-Alignment in per cent, passed rows of all rows; median latency in ms, number of rows with one):

| Agent | Turn-taking (15 rows) | Verbal Backchanneling (16 rows) | Verbal Interruption (23 rows) |
|---|---|---|---|
| Random partner | 93.3 % / 0 ms (14) | 0.0 % / 22732 ms (1) | 13.0 % / 4676 ms (10) |
| Untuned Moshi | 100.0 % / 220 ms (15) | 12.5 % / 2166 ms (2) | 26.1 % / 1132 ms (7) |
| Bid-and-cancel Moshi | 73.3 % / 1668 ms (11) | 0.0 % / none | 17.4 % / 432 ms (4) |
| Gemini 3.1 Flash Live, audio only | 100.0 % / 1172 ms (15) | 0.0 % / none | 43.5 % / 1204 ms (12) |
| OpenAI gpt-realtime, audio only | 100.0 % / 884 ms (15) | 0.0 % / none | 34.8 % / 2776 ms (16) |
| Tavus CVI | 100.0 % / 1876 ms (15) | 0.0 % / none | 8.7 % / 2180 ms (11) |
| Anam | 100.0 % / 5148 ms (15) | 0.0 % / none | 39.1 % / 1400 ms (16) |
| HeyGen LiveAvatar | 100.0 % / 1876 ms (15) | 0.0 % / none | 26.1 % / 1532 ms (13) |

What the tables support:

1. **Untuned Moshi answers faster than every other agent scored here.** Median latency 708 ms against 1108 to
   2092 ms; on Turn-taking rows 220 ms against 884 to 5148 ms. The figure is model time (see Path).
2. **Its TOR-Alignment is in the range of the other agents, not above it.** 42.6 % against 31.5 to 46.3 %, with
   intervals of about ±13 percentage points on 54 rows.
3. **Untuned Moshi is the only agent that passes any Verbal Backchanneling row** (2 of 16; every other agent 0 of 16).
4. **Verbal Interruption is where it loses rows**: 6 of 23 passed, against 10 of 23 for Gemini 3.1 Flash Live.
5. **The bid-and-cancel model is worse than untuned Moshi on these rows.** On Turn-taking it passes 11 of 15 rows
   against 15 of 15, and its median latency there is 1668 ms against 220 ms; it passes no Verbal Backchanneling
   row (untuned: 2 of 16) and 4 of 23 Verbal Interruption rows (untuned: 6 of 23). This matches the late answers
   measured for the token models in the action-token experiments.

## 2. Perception rows (67 timed rows)

| Agent | TOR-Alignment, % | Median latency, ms (rows with a latency) |
|---|---|---|
| Random partner | 70.1 [58.2, 80.6] | 0 (24) |
| Untuned Moshi | 73.1 [62.7, 83.6] | 0 (10) |
| Bid-and-cancel Moshi | 76.1 [65.7, 86.6] | 244 (5) |
| Gemini 3.1 Flash Live, audio only | 68.7 [56.7, 79.1] | 330 (14) |
| OpenAI gpt-realtime, audio only | 74.6 [64.2, 85.1] | 1108 (22) |

A random human partner scores 70.1 % on these rows, and no agent is separable from it. Under this scorer the
perception timing figure does not distinguish agents; no conclusion is drawn from it. Neither Moshi model passes
a Nonverbal Interruption row (0 of 8), which requires reading the user's video.

## 3. Relation to the public leaderboard

The leaderboard (version 1.3, 2026-11-15) lists for the generation table 48.78 % / 1200 ms (Tavus Griffin Lite),
62.75 % / 1200 ms (Atmanity Causeur + Atmee v2), 55.56 % / 1480 ms (Tavus Phoenix-4.5 + Raven-1), 44 % / 2840 ms
(Gemini 2.5 + Anam Cara-3) and 31 % / 3520 ms (Gemini 2.5 + Keyframe), computed by NVIDIA's scorer over 121
samples. The figures of this note come from this repository's scorer, which over the full test split reads 6 to
16 percentage points lower than the paper for the same two models (56 to 60 % against 66 to 72 %; README, Results). They are therefore not
leaderboard rows. Read with that caution, untuned Moshi's latency (708 ms, model time) is below every listed
latency, and its TOR-Alignment (42.6 %) is below the three leading rows.

## 4. Limits

- Model time, not a served model; one seed; no system prompt; audio only.
- 54 timed generation rows: differences under about 25 percentage points between two agents are not resolved,
  except for the paired comparison of the two Moshi models.
- The user is a recording that does not react to the agent.
- Rubric scores (Fluency, Dyadic Affect Match, Nonverbal Cue Appropriateness) were not computed; they need the
  language-model judge and, for the generation bucket, a video of the agent.
