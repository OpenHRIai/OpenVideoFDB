"""Record an avatar service on further rows of a manifest, into its own run folder, rotating through API keys.

    uv run python scripts/run_avatar_extra_rows.py --provider anam --mode a2a --bucket perception \
        --out runs_nv/anam_a2av_perception --key-env ANAM_API_KEY --keys ANAM_API_KEY ANAM_API_KEY2 ... --shards 2

Purpose: the cue questions of docs/protocol.md section 11 need at least 20 true events and 20 non-events per
party; a service that seldom pauses or seldom gives a short utterance does not reach that on the 121 generation
rows alone (results/cue_dimensions.md). The rows recorded here are scored for cues only.

Each of `--shards` workers takes every n-th row and one key at a time (exported as `--key-env` for its
subprocess). `run_manifest` is resumable: rows with a run.json are skipped. A key that records nothing in a pass is
dropped (quota used up); the worker then takes the next free key. Stops when every row is recorded or no key is left.
"""
import argparse
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

from dotenv import dotenv_values

REPO = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True)
    ap.add_argument("--mode", default="a2a")
    ap.add_argument("--manifest", default="manifest/nvidia_test.jsonl")
    ap.add_argument("--bucket", default="perception")
    ap.add_argument("--out", required=True)
    ap.add_argument("--key-env", required=True, help="the variable the provider reads its key from")
    ap.add_argument("--keys", nargs="+", required=True, help="names of .env variables holding keys, used in turn")
    ap.add_argument("--shards", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0, help="first N rows of the bucket only (0 = all)")
    a = ap.parse_args()
    env_file = dotenv_values(REPO / ".env")
    keys: queue.Queue = queue.Queue()
    for k in a.keys:
        if env_file.get(k):
            keys.put(k)
    out = REPO / a.out
    rows = [json.loads(line) for line in (REPO / a.manifest).read_text().splitlines() if line.strip()]
    n_rows = sum(r["bucket"] == a.bucket for r in rows)
    n_rows = min(n_rows, a.limit) if a.limit else n_rows
    done = lambda: sum(1 for _ in out.glob("*/run.json"))

    def worker(i: int) -> None:
        while done() < n_rows:
            try:
                key = keys.get_nowait()
            except queue.Empty:
                return
            while True:                                      # same key while it still records rows
                before = done()
                code = (f"from ovfdb.harness import streamer; streamer.run_manifest({a.manifest!r}, "
                        f"provider={a.provider!r}, mode={a.mode!r}, out={a.out!r}, concurrency=1, "
                        f"bucket={a.bucket!r}, limit={a.limit}, shard=({i}, {a.shards}))")
                env = dict(os.environ, **{a.key_env: env_file[key]})
                r = subprocess.run(["uv", "run", "python", "-c", code], cwd=REPO, env=env)
                print(f"[shard {i}] key {key}: exit {r.returncode}, rows recorded {before} -> {done()} of {n_rows}",
                      flush=True)
                if done() == before:
                    break

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(a.shards)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    print(f"recorded {done()} of {n_rows} rows in {a.out}", flush=True)
    return 0 if done() >= n_rows else 3


if __name__ == "__main__":
    sys.exit(main())
