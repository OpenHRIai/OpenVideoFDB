"""Assemble the release folders of the two cue judges (`release/cue-judge-<corpus>/`).

Copies the version 2 judge files from `data/models/`, replaces the licence text stored in each file by the text the
release carries, adds the hold-out result of each question (`--holdout <summary.json>` of the training repository's
`scripts/cue_gru_holdout2.py`), checks that every network weight is unchanged, and writes `SHA256SUMS`. Nothing is
published by this script.

    uv run python scripts/cue_judge_release.py --holdout-candor <summary.json> --holdout-seamless <summary.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUTS = {"avatar4": "head, gaze, mouth opening, blinks (21 columns)", "gaze4": "head and gaze (16 columns)", "head3": "head only (8 columns)"}
LICENCE = {
    "candor": ("Trained using the CANDOR Corpus from BetterUp Labs, BetterUp, Inc. "
               "(https://huggingface.co/datasets/betterup/candor-processed). The file holds network weights only and no "
               "recordings. Users must comply with clauses 3(e), 5 and 6 of the CANDOR Corpus License: no redistribution "
               "of derivatives of the corpus, respect for participants' privacy, no biometric identification."),
    "seamless": ("Trained on Seamless Interaction (Meta; https://huggingface.co/datasets/facebook/seamless-interaction), "
                 "CC BY-NC 4.0. Non-commercial use only. The file holds network weights only and no recordings."),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--holdout-candor", required=True)
    ap.add_argument("--holdout-seamless", required=True)
    args = ap.parse_args()
    for corpus, hp in (("candor", args.holdout_candor), ("seamless", args.holdout_seamless)):
        hold = json.loads(Path(hp).read_text())
        assert hold["set"] == "holdout", hp
        out = ROOT / "release" / f"cue-judge-{corpus}"; out.mkdir(parents=True, exist_ok=True)
        sums = []
        for inputs in INPUTS:
            name = f"cue_judge_{corpus}_{inputs}_v2.npz"
            with np.load(ROOT / "data/models" / name, allow_pickle=False) as z:
                arrays = {k: z[k] for k in z.files}
            meta = json.loads(str(arrays["meta"]))
            meta["licence"] = LICENCE[corpus]
            meta["inputs_text"] = INPUTS[inputs]
            meta["holdout"] = {task: {"auc": r["judge"]["v"], "lo": r["judge"]["lo"], "hi": r["judge"]["hi"], "n": r["judge"]["n"],
                                      "conversations": r["judge"]["n_conv"], "control_auc": r["control"]["v"]}
                               for key, r in hold["results"].items() if key.startswith(inputs + "/") for task in [key.split("/", 1)[1]]}
            assert set(meta["holdout"]) == set(meta["n_nets"]), (name, meta["holdout"].keys())
            arrays["meta"] = np.array(json.dumps(meta))
            np.savez(out / name, **arrays)
            with np.load(out / name, allow_pickle=False) as a, np.load(ROOT / "data/models" / name, allow_pickle=False) as b:
                assert set(a.files) == set(b.files)
                assert all(np.array_equal(a[k], b[k]) for k in a.files if k != "meta"), f"{name}: a weight changed"
            sums.append(f"{hashlib.sha256((out / name).read_bytes()).hexdigest()}  {name}")
        (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
        print(f"{out}: {len(sums)} judge files")


if __name__ == "__main__":
    main()
