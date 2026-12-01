# Release folders of the cue judge

Prepared 2026-11-30; published 2026-12-01 on Hugging Face as
[OpenHRI/cue-judge-candor](https://huggingface.co/OpenHRI/cue-judge-candor) and
[OpenHRI/cue-judge-seamless](https://huggingface.co/OpenHRI/cue-judge-seamless).

- `cue-judge-candor/`: the judge trained on the CANDOR Corpus. Model card with the notice, link, conditions of use
  and citation the CANDOR Corpus License requires; three judge files; checksums.
- `cue-judge-seamless/`: the judge trained on Seamless Interaction. CC BY-NC 4.0; three judge files; checksums.

The judge files (`*.npz`) are not in git. `uv run python scripts/cue_judge_release.py --holdout-candor <summary.json>
--holdout-seamless <summary.json>` rebuilds them from `data/models/` with the release's licence text and the
hold-out results in each file's metadata; it checks that no network weight differs from the scored files.

Open before publishing: where the two model repositories live and under which names; whether the terms stated in
the CANDOR card (`license: other`) are the ones wanted; a check of the CANDOR removals log on the day of
publication; the date of publication relative to any anonymous review in progress.
