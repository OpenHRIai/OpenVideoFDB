#!/usr/bin/env bash
# Fetch the Unitree G1 description (MJCF and meshes) from MuJoCo Menagerie at a pinned commit, for the body reader
# (ovfdb/score/body_reader.py). The model is BSD-3-Clause (Unitree Robotics); it is downloaded, not included here.
#   scripts/fetch_g1_model.sh        -> data/models/mujoco_menagerie/unitree_g1/
set -euo pipefail
PIN="370c43965323c0944b433b202aac5058b5f907a9"
DEST="$(cd "$(dirname "$0")/.." && pwd)/data/models/mujoco_menagerie"
if [ -f "$DEST/unitree_g1/scene.xml" ]; then
  echo "already present: $DEST/unitree_g1"
  exit 0
fi
rm -rf "$DEST" && mkdir -p "$DEST" && cd "$DEST"
git init -q && git remote add origin https://github.com/google-deepmind/mujoco_menagerie.git
git sparse-checkout init --cone && git sparse-checkout set unitree_g1
# --filter=blob:none downloads only the files the sparse checkout needs, not every robot model of the repository.
git fetch -q --depth 1 --filter=blob:none origin "$PIN" && git checkout -q FETCH_HEAD
echo "fetched unitree_g1 at $PIN into $DEST"
