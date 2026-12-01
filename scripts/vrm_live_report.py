"""Cue judge and timing results of the live-path recordings of the VRM avatar (`scripts/vrm_live_record.py`).

Step 1 (`--prepare`): per clip, write `turn_cues.jsonl` in clip time from the bot's own record of its cue messages
(`server/events.jsonl`).  The bot's times are on its audio-send clock; a session's shift to clip time is estimated in
two parts: the arrival shift (median over the cue messages of arrival time on the page minus the bot's `now_ms`) and
the sound lag (median over the turns with a measured first sound of: the nearest voiced start in the recorded
`agent.wav` minus the shifted `onset_ms`).  Both parts are written to `live_shift.json`.

Step 2 (default): read `<clip>/cues.json` (`ovfdb score-cues`), `cues_seamless_v2.json` (`vrm_cues_second_judge.py`),
`turn_cues.jsonl`, the tracker's output and the session records; write `runs/vrm_live_cues/report.json` and print
tables.
    uv run python scripts/vrm_live_report.py --prepare runs_nv/vrm_live_moshi_bidcancel ...
    uv run python scripts/vrm_live_report.py
"""

import argparse
import json
from pathlib import Path

import numpy as np

from ovfdb.score import cue_judge as J
from ovfdb.score import cues as C
from ovfdb.score import lanes as L
from ovfdb.score import vad

ROOT = Path("runs_nv")
LIVE = {"tokens": "vrm_live_moshi_bidcancel", "hidden": "vrm_live_moshi_bidcancel_notokens", "base": "vrm_live_moshi_base"}
OFFLINE = {"tokens": "vrm_avatar_moshi_bidcancel_max04_eyes_tokens", "hidden": "vrm_avatar_moshi_bidcancel_max04_eyes_notokens",
           "base": "vrm_avatar_moshi_base_max04_eyes"}
OTHERS = ["heygen_a2av", "anam_a2av", "tavus_av2av"]
PEOPLE = Path("runs/cues_people/nvidia_test")
N_BOOT = 2000
JOIN_S, HORIZON_S = 0.64, 2.0


# ------------------------------------------------------------------ step 1: cue messages in clip time
def prepare(run: Path) -> None:
    shifts = {}
    for clip in sorted(p.parent for p in run.glob("*/run.json")):
        ev = clip / "server" / "events.jsonl"
        cc = clip / "client_cues.jsonl"
        if not ev.exists() or not cc.exists():
            continue
        arrivals = [json.loads(x) for x in cc.read_text().splitlines()]
        d = [a["clip_s"] * 1000 - a["message"]["data"]["now_ms"] for a in arrivals if a["message"].get("data", {}).get("now_ms") is not None]
        if not d:
            continue
        arrival_shift = float(np.median(d))
        msgs = [json.loads(x)["msg"] for x in ev.read_text().splitlines() if '"turn_cue"' in x]
        starts = np.array([s for s, _ in J.utterances(vad.detect(clip / "agent.wav").regions)])
        last = {}
        for m in msgs:
            last[m["turn"]] = m
        res = []
        for m in last.values():
            if m.get("onset_exact") and m.get("onset_ms") is not None and len(starts):
                t = (m["onset_ms"] + arrival_shift) / 1000
                k = int(np.argmin(np.abs(starts - t)))
                if abs(starts[k] - t) < 1.0:
                    res.append((starts[k] - t) * 1000)
        lag = float(np.median(res)) if res else 0.0
        shift = arrival_shift + lag

        def conv(m: dict) -> dict:
            out = dict(m)
            for k in ("onset_ms", "end_ms", "end_predicted_ms", "now_ms"):
                if out.get(k) is not None:
                    out[k] = round(out[k] + shift, 1)
            out["segments"] = [{k: (None if v is None else round(v + shift, 1)) for k, v in s.items()} for s in m.get("segments") or []]
            return out

        seen, lines = set(), []
        for m in msgs:                                   # the heartbeat repeats a state once a second: keep changes only
            key = (m["turn"], m["rev"], m["status"])
            if key in seen:
                continue
            seen.add(key); lines.append(json.dumps(conv(m)))
        (clip / "turn_cues.jsonl").write_text("\n".join(lines) + "\n")
        shifts[clip.name] = {"arrival_shift_ms": round(arrival_shift, 1), "sound_lag_ms": round(lag, 1), "turns_matched": len(res),
                             "sound_lag_spread_ms": round(float(np.std(res)), 1) if res else None}
    (run / "live_shift.json").write_text(json.dumps(shifts, indent=1))
    lags = [v["sound_lag_ms"] for v in shifts.values() if v["turns_matched"]]
    print(f"{run.name}: {len(shifts)} clips, sound lag median {np.median(lags):.0f} ms (5th to 95th percentile "
          f"{np.percentile(lags, 5):.0f} to {np.percentile(lags, 95):.0f})", flush=True)


# ------------------------------------------------------------------ step 2: tables
def clips_of(run: Path, name: str = "cues.json") -> dict[str, list[dict]]:
    return {f.parent.name: json.loads(f.read_text())["questions"] for f in sorted(run.glob(f"*/{name}"))}


def split(qs, task, keep=None):
    pos = [q["p"] for q in qs if q["task"] == task and q["scored"] and q["y"] == 1 and (keep is None or keep(q))]
    neg = [q["p"] for q in qs if q["task"] == task and q["scored"] and q["y"] == 0]
    return pos, neg


def auc_ci(per: list[tuple[list, list]]) -> dict:
    pos = [p for c in per for p in c[0]]; neg = [p for c in per for p in c[1]]
    r = {"n_pos": len(pos), "n_neg": len(neg), "auc": None}
    if len(pos) >= 5 and len(neg) >= 5:
        rng = np.random.default_rng(0); vals = []
        for _ in range(N_BOOT):
            pick = rng.integers(0, len(per), len(per))
            bp = [p for i in pick for p in per[i][0]]; bn = [p for i in pick for p in per[i][1]]
            if bp and bn:
                vals.append(C.auc(bp, bn))
        lo, hi = np.percentile(vals, [2.5, 97.5])
        r.update(auc=round(float(C.auc(pos, neg)), 3), lo=round(float(lo), 3), hi=round(float(hi), 3))
    return r


def difference(a: dict, b: dict, task: str) -> dict:
    """AUC of run a minus AUC of run b, resampling the clips both have.  The two runs are different conversations
    with the same recorded users, so this is a difference between runs, not between renderings of one audio."""
    a = {k.split("__")[0]: v for k, v in a.items()}; b = {k.split("__")[0]: v for k, v in b.items()}   # folder name to clip id
    names = sorted(set(a) & set(b))
    pa = [split(a[n], task) for n in names]; pb = [split(b[n], task) for n in names]
    flat = lambda per, k: [p for c in per for p in c[k]]
    if min(len(flat(pa, 0)), len(flat(pa, 1)), len(flat(pb, 0)), len(flat(pb, 1))) < 5:
        return {"diff": None}
    d0 = C.auc(flat(pa, 0), flat(pa, 1)) - C.auc(flat(pb, 0), flat(pb, 1))
    rng = np.random.default_rng(0); vals = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(names), len(names))
        xa = [pa[i] for i in pick]; xb = [pb[i] for i in pick]
        if flat(xa, 0) and flat(xa, 1) and flat(xb, 0) and flat(xb, 1):
            vals.append(C.auc(flat(xa, 0), flat(xa, 1)) - C.auc(flat(xb, 0), flat(xb, 1)))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {"diff": round(float(d0), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3), "clips": len(names)}


def turns_of(clip: Path) -> list[dict]:
    """The last state of every turn of a clip, from `turn_cues.jsonl`, with whether an end was ever predicted."""
    f = clip / "turn_cues.jsonl"
    last: dict = {}
    if f.exists():
        for line in f.read_text().splitlines():
            m = json.loads(line); t = last.setdefault(m["turn"], {"pred": False})
            t["pred"] |= m.get("end_predicted_ms") is not None
            t.update(m)
    return list(last.values())


def by_announcement(run: Path, clips: dict) -> dict:
    """Bid questions limited to announced or unannounced utterances (a turn that a bid token opened starts within 0.3 s
    of the true event), and turn end against pause limited to turn ends the model announced with `<end>` (such a turn
    ends within 0.35 s of the question's moment or of the stop it refers to).  All non-events are kept."""
    out = {}
    turns = {n: turns_of(run / n) for n in clips}
    for task in ("bid", "bid_short"):
        for label, want in (("announced", True), ("unannounced", False)):
            per = []
            for n, qs in clips.items():
                ann = [t["onset_ms"] / 1000 for t in turns[n] if t.get("onset_exact") and t.get("announced")]
                per.append(split(qs, task, keep=lambda q: any(abs(q["t"] - a) <= 0.3 for a in ann) == want))
            out[f"{task}_{label}"] = auc_ci(per)
    for task, off in (("sp-0.3", -0.3), ("sp+0.3", 0.3)):
        for label, want in (("announced", True), ("unannounced", False)):
            per = []
            for n, qs in clips.items():
                e = [t["end_ms"] / 1000 for t in turns[n] if t["pred"] and t.get("status") == "ended" and t.get("end_ms") is not None]
                per.append(split(qs, task, keep=lambda q: any(abs(q["t"] - x) <= 0.35 or abs(q["t"] - off - x) <= 0.35 for x in e) == want))
            out[f"{task}_{label}"] = auc_ci(per)
    allt = [t for n in clips for t in turns[n]]
    spoken = [t for t in allt if t.get("onset_exact")]
    ended = [t for t in spoken if t.get("status") == "ended"]
    out["turns"] = {"all": len(allt), "spoken": len(spoken), "spoken_announced": sum(bool(t.get("announced")) for t in spoken),
                    "bids_withdrawn_or_not_followed": sum(bool(t.get("announced")) and not t.get("onset_exact") for t in allt),
                    "ended": len(ended), "ended_with_end_token": sum(t["pred"] for t in ended)}
    return out


def eye_trace(run: Path, clips: dict, task: str, lanes_of=lambda run, name: run / name / "lanes") -> dict:
    """Mean tracked eye angle in the head (degrees; arcsine of 3.2 times the iris offset) minus the clip's median, every
    0.1 s from 2 s before to 1.5 s after a question's event time (`bid`: first sound of a long utterance; `sp-0.3`: the
    stop of the party's speech), for true events and non-events."""
    offs = np.arange(-20, 16)
    acc = {1: [], 0: []}
    for name, qs in clips.items():
        d = lanes_of(run, name)
        if not (d / "face.npy").exists():
            continue
        face, meta = L.load(d); fps = meta["fps"]
        v = np.degrees(np.arcsin(np.clip(3.2 * face[:, meta["features"].index("iris_dx")].astype(np.float64), -1, 1)))
        v = v - np.nanmedian(v)
        for q in qs:
            if q["task"] != task or not q["scored"]:
                continue
            k = int(round(q["t"] * fps)) + offs
            if k.min() < 0 or k.max() >= len(v):
                continue
            acc[q["y"]].append(v[k])
    m = lambda rows: [None if not np.isfinite(x) else round(float(x), 2) for x in np.nanmean(np.array(rows), 0)] if rows else None
    return {"offset_s": (offs / 10).round(1).tolist(), "event": m(acc[1]), "non_event": m(acc[0]), "n": [len(acc[1]), len(acc[0])]}


def response_gaps(run: Path, manifest: dict) -> dict:
    """Response gap: for every utterance of the recorded user (voiced regions closer than 0.64 s joined) after whose
    last sound the agent is the next to start, within 2 s, and the agent was silent at that last sound: the agent's
    first sound minus the user's last sound, in ms.  Also the share of user utterance ends that the agent takes up this
    way, and the share of the clip the agent speaks."""
    gaps, ends, speak, dur = [], 0, 0.0, 0.0
    for clip in sorted(p.parent for p in run.glob("*/run.json")):
        row = manifest.get(clip.name.split("__")[0])
        if row is None or not (clip / "agent.wav").exists():
            continue
        agent = J.utterances(vad.detect(clip / "agent.wav").regions)
        user = J.utterances(vad.detect(Path(row["user_audio_path"])).regions)
        speak += sum(e - s for s, e in agent); dur += row["duration_s"]
        for i, (us, ue) in enumerate(user):
            if ue > row["duration_s"] - HORIZON_S:
                continue
            ends += 1
            if any(s < ue < e for s, e in agent):
                continue
            nxt_agent = min((s for s, _ in agent if s >= ue), default=None)
            nxt_user = user[i + 1][0] if i + 1 < len(user) else None
            if nxt_agent is not None and nxt_agent - ue <= HORIZON_S and (nxt_user is None or nxt_agent < nxt_user):
                gaps.append((nxt_agent - ue) * 1000)
    g = np.array(gaps)
    rng = np.random.default_rng(0)
    ci = np.percentile([np.median(g[rng.integers(0, len(g), len(g))]) for _ in range(N_BOOT)], [2.5, 97.5]) if len(g) > 1 else [None, None]
    return {"user_utterance_ends": ends, "taken_up": len(g), "taken_up_share_pct": round(100 * len(g) / max(ends, 1), 1),
            "gap_median_ms": round(float(np.median(g)), 0) if len(g) else None, "gap_median_ci95": [None if x is None else round(float(x)) for x in ci],
            "gap_quartiles_ms": [round(float(x)) for x in np.percentile(g, [25, 75])] if len(g) else None,
            "agent_speaking_share_pct": round(100 * speak / max(dur, 1e-6), 1)}


def session_stats(run: Path) -> dict:
    """What the live sessions were like: from each clip's `run.json`, `live_shift.json` and the bot's record."""
    fps, ready, lag, rtt, jit, step, over, steps, marked, tokens = [], [], [], [], [], [], 0, 0, 0, {}
    shifts = json.loads((run / "live_shift.json").read_text()) if (run / "live_shift.json").exists() else {}
    for f in sorted(run.glob("*/run.json")):
        if f.parent.name.startswith("_"):
            continue
        r = json.loads(f.read_text()); lv = r["meta"]["live"]
        fps.append(lv["page_pictures_per_second"]["median"]); ready.append(lv["connect_to_bot_ready_s"]); marked += bool(r["errors"])
        s = shifts.get(f.parent.name)
        if s and s["turns_matched"]:
            lag.append(s["sound_lag_ms"])
        sv = f.parent / "server"
        if (sv / "speech_steps.jsonl").exists():
            for line in (sv / "speech_steps.jsonl").read_text().splitlines():
                x = json.loads(line)
                if "t_audio_out_ms" in x:
                    step.append(x["t_audio_out_ms"] - x["t_start_ms"])
                t = x.get("text")
                if t and t.startswith("<") and t.endswith(">"):
                    tokens[t] = tokens.get(t, 0) + 1
        if (sv / "client.jsonl").exists():
            d = [json.loads(x)["data"].get("delay") for x in (sv / "client.jsonl").read_text().splitlines()]
            d = [x for x in d if x and x.get("rttMs") is not None]
            if d:
                rtt.append(float(np.median([x["rttMs"] for x in d]))); jit.append(float(np.median([x["jitterMs"] for x in d])))
    step = np.array(step)
    q = lambda v: [round(float(x), 1) for x in np.percentile(v, [5, 50, 95])] if len(v) else None
    return {"clips": len(fps), "clips_marked": marked, "page_pictures_per_second_5_50_95": q(fps), "connect_to_ready_s_5_50_95": q(ready),
            "sound_lag_ms_5_50_95": q(lag), "round_trip_ms_5_50_95": q(rtt), "receive_buffer_ms_5_50_95": q(jit),
            "step_ms_5_50_95": q(step), "steps": int(len(step)), "steps_over_80ms": int((step > 80).sum()), "action_tokens": tokens}


def timing_cell(run: Path) -> dict | None:
    f = run / "timing_summary.json"
    if not f.exists():
        return None
    rows = [x for x in json.loads(f.read_text())["rows"] if x["bucket"] == "generation" and x["passed"] is not None]
    rng = np.random.default_rng(0)
    p = np.array([100.0 * x["passed"] for x in rows]); lat = np.array([x["latency_ms"] for x in rows if x["latency_ms"] is not None], float)
    boot = lambda v, f: [round(float(x), 1) for x in np.percentile([f(v[rng.integers(0, len(v), len(v))]) for _ in range(N_BOOT)], [2.5, 97.5])]
    return {"rows": len(p), "tor_alignment_pct": round(float(p.mean()), 1), "tor_ci95": boot(p, np.mean), "rows_with_latency": len(lat),
            "median_latency_ms": float(np.median(lat)) if len(lat) else None, "latency_ci95": boot(lat, np.median) if len(lat) > 1 else None,
            "passed": {f"{x['clip_id']}": x["passed"] for x in rows}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", nargs="*", default=None)
    a = ap.parse_args()
    if a.prepare is not None:
        for run in a.prepare:
            prepare(Path(run))
        return

    manifest = {r["clip_id"]: r for r in map(json.loads, Path("manifest/nvidia_test.jsonl").read_text().splitlines()) if r["bucket"] == "generation"}
    res: dict = {"runs": {}, "differences": {}, "timing": {}}
    cl, cl2 = {}, {}
    names = {**{f"live_{k}": v for k, v in LIVE.items()}, **{f"offline_{k}": v for k, v in OFFLINE.items()}, **{k: k for k in OTHERS}}
    for label, name in names.items():
        run = ROOT / name
        c = clips_of(run)
        if not c:
            continue
        cl[label] = c; cl2[label] = clips_of(run, "cues_seamless_v2.json")
        r = {"folder": str(run), "clips": len(c),
             "candor_judge": {t: J.auc_with_interval(list(c.values()), t, n_boot=N_BOOT) for t in J.TASKS},
             "seamless_judge": {t: J.auc_with_interval(list(cl2[label].values()), t, n_boot=N_BOOT) for t in J.TASKS} if cl2[label] else None,
             "face_found_share_mean": round(float(np.mean([json.loads((run / n / "cues.json").read_text())["face_found_share"] for n in c])), 4)}
        if name.startswith("vrm_"):
            r["by_announcement"] = by_announcement(run, c)
            r["eye_trace"] = {t: eye_trace(run, c, t) for t in ("bid", "sp-0.3")}
        r["response"] = response_gaps(run, manifest)          # also for the commercial avatars
        if label.startswith("live_"):
            r["sessions"] = session_stats(run)
        res["runs"][label] = r
        t = timing_cell(run)
        if t:
            res["timing"][label] = t
    for name in ("moshi_base_a2a", "moshi_human_cancel_a2a"):
        t = timing_cell(ROOT / name)
        if t:
            res["timing"][name] = t
    if PEOPLE.exists():
        c = clips_of(PEOPLE)
        res["runs"]["people"] = {"clips": len(c), "candor_judge": {t: J.auc_with_interval(list(c.values()), t, n_boot=N_BOOT) for t in J.TASKS}}
    for x, y in (("live_tokens", "live_base"), ("live_tokens", "live_hidden"), ("live_tokens", "offline_tokens"), ("live_base", "offline_base"),
                 ("live_hidden", "offline_hidden"), ("offline_tokens", "offline_hidden"), ("offline_tokens", "offline_base")):
        if x in cl and y in cl:
            res["differences"][f"{x} minus {y}"] = {t: difference(cl[x], cl[y], t) for t in J.TASKS}
    tm = res["timing"]
    for x, y in (("live_tokens", "live_base"), ("live_tokens", "moshi_human_cancel_a2a"), ("live_base", "moshi_base_a2a")):
        if x in tm and y in tm:
            keys = sorted(set(tm[x]["passed"]) & set(tm[y]["passed"]))
            d = np.array([100.0 * (tm[x]["passed"][k] - tm[y]["passed"][k]) for k in keys])
            rng = np.random.default_rng(0)
            b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(N_BOOT)]
            res["timing"][f"{x} minus {y}"] = {"rows": len(d), "diff_pct_points": round(float(d.mean()), 1),
                                                 "ci95": [round(float(v), 1) for v in np.percentile(b, [2.5, 97.5])]}
    for v in tm.values():
        v.pop("passed", None)

    Path("runs/vrm_live_cues").mkdir(parents=True, exist_ok=True)
    Path("runs/vrm_live_cues/report.json").write_text(json.dumps(res, indent=1))

    f = lambda r: "too few" if not r or r.get("auc") is None else f"{r['auc']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] ({r['n_pos']} / {r['n_neg']})"
    for judge in ("candor_judge", "seamless_judge"):
        print(f"\n{judge}\n| run | clips | " + " | ".join(J.QUESTION[t] for t in J.TASKS) + " |\n|---|---|" + "---|" * len(J.TASKS))
        for label, r in res["runs"].items():
            if r.get(judge):
                print(f"| {label} | {r['clips']} | " + " | ".join(f(r[judge][t]) for t in J.TASKS) + " |")
    print()
    for k, v in res["differences"].items():
        print(k, {t: (None if x["diff"] is None else f"{x['diff']:+.3f} [{x['lo']:+.3f}, {x['hi']:+.3f}]") for t, x in v.items()})
    print()
    for label, r in res["runs"].items():
        if "by_announcement" in r:
            b = r["by_announcement"]
            print(label, "turns", b["turns"], "| found", r["face_found_share_mean"])
            print("   ", {k: f(v) for k, v in b.items() if k != "turns"})
        print(label, "response", r["response"])
        if "sessions" in r:
            print("    sessions", r["sessions"])
    print()
    for k, v in res["timing"].items():
        print("timing", k, v)
    print()
    for label, r in res["runs"].items():
        for t in ("bid", "sp-0.3"):
            tr = r.get("eye_trace", {}).get(t)
            if tr and tr["event"]:
                pick = [i for i, o in enumerate(tr["offset_s"]) if round(o * 10) % 2 == 0 and -1.0 <= o <= 0.6]
                print(f"eye trace {label} {t} n {tr['n']}: event", {tr["offset_s"][i]: tr["event"][i] for i in pick},
                      "| non-event", {tr["offset_s"][i]: tr["non_event"][i] for i in pick})


if __name__ == "__main__":
    main()
