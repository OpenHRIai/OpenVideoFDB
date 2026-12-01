#!/bin/sh
# Second set of loopback conditions: the same as the first set, with the played-out recorder (canvas copy of each
# presented frame) running beside the production recorder. Names start with p_.
cd "$(dirname "$0")/.." || exit 1
P="uv run python scripts/av_offset_probe.py loopback --seconds 40"
$P --name p_base_sync1 --repeats 3
$P --name p_base_sync0 --sync 0 --repeats 3
$P --name p_vdelay300_sync1 --vdelay 300 --repeats 3
$P --name p_vdelay300_sync0 --vdelay 300 --sync 0 --repeats 3
$P --name p_adelay300_sync0 --adelay 300 --sync 0 --repeats 3
$P --name p_vjitter300_sync0 --vjitter 300 --sync 0 --repeats 3
$P --name p_vjitter300_sync1 --vjitter 300 --repeats 3
