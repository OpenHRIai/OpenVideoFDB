#!/bin/sh
# The 15 paid probe sessions of results/av_offset_source.md step 3 (approved 2026-11-23): 4 clips + 1 repeat per vendor.
cd "$(dirname "$0")/.." || exit 1
A=6286db01-6e2a-4c13-8fad-73c722142a80; B=3a639992-7aaf-42a8-8eb7-b8beb7557af8
C=d8db0ce7-faaa-4d49-8412-097c60b6b5f7; D=269ab096-7ec9-4fd3-a056-ee95715eb305
P="uv run python scripts/av_offset_probe.py vendor"
for v in heygen anam tavus; do
  $P --vendor $v --rows $D $A $B $C
  $P --vendor $v --rows $A --tag _repeat
done
