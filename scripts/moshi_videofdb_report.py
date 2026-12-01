"""Timing comparison of the Moshi runs with the runs already scored on the NVIDIA test split.

Reads `<run>/timing_summary.json` and the per-row `timing.json` files; writes
`runs/moshi_videofdb/timing_comparison.json` and prints markdown tables.
    uv run python scripts/moshi_videofdb_report.py
"""

import json
import statistics as st
from pathlib import Path

import numpy as np

RUNS = ["gt", "random", "moshi_base_a2a", "moshi_human_cancel_a2a", "gemini_live_a2a", "openai_realtime_a2a",
        "tavus_av2av", "anam_a2av", "heygen_a2av"]
ROOT = Path("runs_nv")
rng = np.random.default_rng(0)


def ci(v, f=np.mean, n=2000):
    v = np.asarray(v, float)
    if len(v) < 2:
        return None
    b = [f(v[rng.integers(0, len(v), len(v))]) for _ in range(n)]
    return [round(float(np.percentile(b, 2.5)), 1), round(float(np.percentile(b, 97.5)), 1)]


def cell(rows):
    p = [100.0 * r["passed"] for r in rows if r["passed"] is not None]
    lat = [r["latency_ms"] for r in rows if r["passed"] is not None and r["latency_ms"] is not None]
    return {"n": len(p), "tor_alignment_pct": round(float(np.mean(p)), 1) if p else None, "tor_ci95": ci(p) if p else None,
            "n_latency": len(lat), "median_latency_ms": st.median(lat) if lat else None,
            "latency_ci95": ci(lat, np.median) if lat else None}


def overlap_stats(run):
    """Per row of the generation bucket: agent speech in the clip and agent-over-user overlap, from timing.json."""
    out = []
    for f in sorted((ROOT / run).glob("*/*/timing.json")):
        d = json.loads(f.read_text())
        segs = d.get("segments") or []
        spoken = sum(s.get("end", s.get("end_s", 0)) - s.get("start", s.get("start_s", 0)) for s in segs if isinstance(s, dict))
        ov = d.get("overlap") or {}
        out.append({"clip_id": d["clip_id"], "bucket": d["bucket"], "dynamic_type": d["dynamic_type"],
                    "duration_s": d["duration_s"], "agent_speech_s": round(spoken, 2), "overlap": ov})
    return out


res = {}
for run in RUNS:
    f = ROOT / run / "timing_summary.json"
    if not f.exists():
        continue
    rows = json.loads(f.read_text())["rows"]
    r = {"all_rows": len(rows)}
    for b in ("perception", "generation"):
        br = [x for x in rows if x["bucket"] == b]
        r[b] = cell(br)
        r[b + "_by_dynamic"] = {dyn: cell([x for x in br if x["dynamic_type"] == dyn])
                                for dyn in sorted({x["dynamic_type"] for x in br if x["passed"] is not None})}
    ov = overlap_stats(run)
    share = [o["agent_speech_s"] / o["duration_s"] for o in ov if o["duration_s"]]
    r["agent_speech_share_median_pct"] = round(100 * st.median(share), 1) if share else None
    r["overlap_keys"] = sorted({k for o in ov for k in o["overlap"]})
    for k in r["overlap_keys"]:
        v = [o["overlap"][k] for o in ov if isinstance(o["overlap"].get(k), (int, float))]
        if v:
            r[f"overlap_{k}_mean"] = round(float(np.mean(v)), 2)
    res[run] = r

# paired difference of the two Moshi models on the rows both have
a = {(x["clip_id"], x["bucket"]): x for x in json.loads((ROOT / "moshi_base_a2a/timing_summary.json").read_text())["rows"]}
b = {(x["clip_id"], x["bucket"]): x for x in json.loads((ROOT / "moshi_human_cancel_a2a/timing_summary.json").read_text())["rows"]}
for bucket in ("perception", "generation"):
    d = [100.0 * (b[k]["passed"] - a[k]["passed"]) for k in a if k in b and k[1] == bucket and a[k]["passed"] is not None
         and b[k]["passed"] is not None]
    res[f"paired_human_cancel_minus_base_{bucket}"] = {"n": len(d), "diff_pct_points": round(float(np.mean(d)), 1),
                                                         "ci95": ci(d)}

Path("runs/moshi_videofdb").mkdir(parents=True, exist_ok=True)
Path("runs/moshi_videofdb/timing_comparison.json").write_text(json.dumps(res, indent=1))

for bucket in ("generation", "perception"):
    print(f"\n### {bucket}\n| run | n | TOR-Alignment % [95% interval] | median latency ms [95% interval] (n) |\n|---|---|---|---|")
    for run, r in res.items():
        if not run.startswith("paired") and r[bucket]["n"]:
            c = r[bucket]
            print(f"| {run} | {c['n']} | {c['tor_alignment_pct']} {c['tor_ci95']} | {c['median_latency_ms']} {c['latency_ci95']} ({c['n_latency']}) |")
    dyns = sorted({d for run, r in res.items() if not run.startswith("paired") for d in r[bucket + "_by_dynamic"]})
    print(f"\n| run | " + " | ".join(dyns) + " |\n|---|" + "---|" * len(dyns))
    for run, r in res.items():
        if run.startswith("paired") or not r[bucket]["n"]:
            continue
        cells = []
        for d in dyns:
            c = r[bucket + "_by_dynamic"].get(d)
            cells.append(f"{c['tor_alignment_pct']} % (n {c['n']}) / {c['median_latency_ms']} ms (n {c['n_latency']})" if c else "")
        print(f"| {run} | " + " | ".join(cells) + " |")
print()
for run, r in res.items():
    if run.startswith("paired"):
        print(run, r)
    else:
        print(run, "speech share", r["agent_speech_share_median_pct"], {k: v for k, v in r.items() if k.startswith("overlap_") and k != "overlap_keys"})
