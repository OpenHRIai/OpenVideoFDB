#!/bin/sh
# The loopback control conditions of results/av_offset_source.md, one after another (about 50 s per run).
# vdelay / adelay / vjitter: milliseconds by which encoded video / audio frames are held back before sending;
# sync=1: audio and video tracks in one MediaStream (one synchronisation group), sync=0: separate streams.
cd "$(dirname "$0")/.." || exit 1
P="uv run python scripts/av_offset_probe.py loopback --seconds 40"
$P --name base_sync1 --repeats 5
$P --name base_sync0 --sync 0 --repeats 5
$P --name vdelay300_sync1 --vdelay 300 --repeats 3
$P --name vdelay300_sync0 --vdelay 300 --sync 0 --repeats 3
$P --name adelay300_sync1 --adelay 300 --repeats 3
$P --name adelay300_sync0 --adelay 300 --sync 0 --repeats 3
$P --name vjitter300_sync1 --vjitter 300 --repeats 3
$P --name vjitter300_sync0 --vjitter 300 --sync 0 --repeats 3
# machine under load: 10 busy processes on a 10-core laptop during the run
for i in 1 2 3 4 5 6 7 8 9 10; do (yes > /dev/null &) ; done
$P --name load_sync1 --repeats 3
$P --name load_sync0 --sync 0 --repeats 3
pkill -x yes
