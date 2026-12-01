"""Cue judge results of the VRM renders of the Moshi runs, with the runs they are compared with.

Reads `<run>/<clip>/cues.json` (written by `ovfdb score-cues`), `turn_cues.jsonl` and the tracker's output; writes
`runs/vrm_moshi_cues/report.json` and prints markdown tables.
    uv run python scripts/vrm_cues_report.py
"""

import json
from pathlib import Path

import numpy as np

from ovfdb.score import cue_judge as J
from ovfdb.score import cues as C
from ovfdb.score import lanes as L

ROOT = Path("runs_nv")
PEOPLE = Path("runs/cues_people/nvidia_test")
RUNS = ["vrm_avatar_moshi_base", "vrm_avatar_moshi_bidcancel_notokens", "vrm_avatar_moshi_bidcancel", "vrm_avatar_moshi_bidcancel_fullbid",
        "vrm_avatar_moshi_bidcancel_gain16_notokens", "vrm_avatar_moshi_bidcancel_gain16_tokens", "vrm_avatar_moshi_bidcancel_gain16_fullbid",
        "vrm_riki_moshi_bidcancel_notokens", "vrm_riki_moshi_bidcancel",
        # the eyes drawn at the asked angle (`--eye-direct`); `_end`: the realizer plans its yield on the <end> token
        "vrm_avatar_moshi_base_gain16_eyes",
        "vrm_avatar_moshi_bidcancel_gain16_eyes_notokens", "vrm_avatar_moshi_bidcancel_gain16_eyes_tokens",
        "vrm_avatar_moshi_bidcancel_gain16_eyes_tokens_end", "vrm_avatar_moshi_bidcancel_gain16_eyes_fullbid_end",
        # the client and generator as changed on 2026-11-30 (`max04_eyes_tokens`): mouth gain 1.6 with an upper limit of
        # 0.4, eyes at the asked angle, a bid token starts the whole bid, an end token gives the end ahead.
        # `mouthonly`: a bid token moves the mouth alone (before); `noend`: the end token is not passed on (before);
        # `fileeyes`: the eyes drawn through the model file's range maps (before)
        "vrm_avatar_moshi_base_max04_eyes", "vrm_avatar_moshi_bidcancel_max04_eyes_notokens", "vrm_avatar_moshi_bidcancel_max04_eyes_mouthonly",
        "vrm_avatar_moshi_bidcancel_max04_eyes_tokens_noend", "vrm_avatar_moshi_bidcancel_max04_fileeyes_tokens",
        "vrm_avatar_moshi_bidcancel_max04_eyes_tokens",
        # the client's default model, riki_minami, in the same configuration: its mouth through `aa` alone
        # (`aaonly`, before its entry in the client's table) and through `aa` and `oh` together
        "vrm_riki_aaonly_moshi_bidcancel_max04_eyes_notokens", "vrm_riki_aaonly_moshi_bidcancel_max04_eyes_tokens",
        "vrm_riki_moshi_bidcancel_max04_eyes_notokens", "vrm_riki_moshi_bidcancel_max04_eyes_tokens",
        "heygen_a2av", "anam_a2av", "tavus_av2av"]
# on the announced utterances only (labels of the run with tokens)
def paired_announced(a_run: str, b_run: str, task: str, allclips: dict) -> dict:
    lab = ROOT / LABELS_FROM.get(a_run, a_run)
    def keep(clips):
        out = {}
        for n, qs in clips.items():
            ann, _ = announced_starts(lab, n)
            out[n] = [q for q in qs if q["y"] == 0 or any(abs(q["t"] - x) <= 0.3 for x in ann)]
        return out
    return paired(keep(allclips[a_run]), keep(allclips[b_run]), task)


PAIRS = [("vrm_avatar_moshi_bidcancel", "vrm_avatar_moshi_bidcancel_notokens"),
         ("vrm_avatar_moshi_bidcancel_fullbid", "vrm_avatar_moshi_bidcancel_notokens"),
         ("vrm_avatar_moshi_bidcancel_fullbid", "vrm_avatar_moshi_bidcancel"),
         ("vrm_avatar_moshi_bidcancel_gain16_tokens", "vrm_avatar_moshi_bidcancel_gain16_notokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_fullbid", "vrm_avatar_moshi_bidcancel_gain16_notokens"),
         ("vrm_riki_moshi_bidcancel", "vrm_riki_moshi_bidcancel_notokens"),
         # eyes drawn at the asked angle: the tokens' effect, the end token's effect, and the eyes' effect
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_tokens", "vrm_avatar_moshi_bidcancel_gain16_eyes_notokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_tokens_end", "vrm_avatar_moshi_bidcancel_gain16_eyes_notokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_fullbid_end", "vrm_avatar_moshi_bidcancel_gain16_eyes_notokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_tokens_end", "vrm_avatar_moshi_bidcancel_gain16_eyes_tokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_tokens", "vrm_avatar_moshi_bidcancel_gain16_tokens"),
         ("vrm_avatar_moshi_bidcancel_gain16_eyes_notokens", "vrm_avatar_moshi_bidcancel_gain16_notokens"),
         # the client as changed on 2026-11-30: the tokens' effect, then the effect of each change against its "before"
         ("vrm_avatar_moshi_bidcancel_max04_eyes_tokens", "vrm_avatar_moshi_bidcancel_max04_eyes_notokens"),
         ("vrm_avatar_moshi_bidcancel_max04_eyes_tokens_noend", "vrm_avatar_moshi_bidcancel_max04_eyes_mouthonly"),
         ("vrm_avatar_moshi_bidcancel_max04_eyes_tokens", "vrm_avatar_moshi_bidcancel_max04_eyes_tokens_noend"),
         ("vrm_avatar_moshi_bidcancel_max04_eyes_tokens", "vrm_avatar_moshi_bidcancel_max04_fileeyes_tokens"),
         ("vrm_avatar_moshi_bidcancel_max04_eyes_tokens", "vrm_avatar_moshi_bidcancel_gain16_eyes_fullbid_end"),
         ("vrm_avatar_moshi_bidcancel_max04_eyes_mouthonly", "vrm_avatar_moshi_bidcancel_max04_eyes_notokens"),
         ("vrm_riki_aaonly_moshi_bidcancel_max04_eyes_tokens", "vrm_riki_aaonly_moshi_bidcancel_max04_eyes_notokens"),
         ("vrm_riki_moshi_bidcancel_max04_eyes_tokens", "vrm_riki_moshi_bidcancel_max04_eyes_notokens"),
         ("vrm_riki_moshi_bidcancel_max04_eyes_tokens", "vrm_riki_aaonly_moshi_bidcancel_max04_eyes_tokens")]
N_BOOT = 2000


def clips_of(run: Path) -> dict[str, list[dict]]:
    return {f.parent.name: json.loads(f.read_text())["questions"] for f in sorted(run.glob("*/cues.json"))}


def split(qs, task, keep=None):
    pos = [q["p"] for q in qs if q["task"] == task and q["scored"] and q["y"] == 1 and (keep is None or keep(q))]
    neg = [q["p"] for q in qs if q["task"] == task and q["scored"] and q["y"] == 0]
    return pos, neg


def paired(a: dict, b: dict, task: str, seed: int = 0) -> dict:
    """AUC of run a minus AUC of run b over the clips both have, resampling clips; both runs share audio and events."""
    names = sorted(set(a) & set(b))
    pa = [split(a[n], task) for n in names]; pb = [split(b[n], task) for n in names]
    flat = lambda per, k: [p for c in per for p in c[k]]
    if min(len(flat(pa, 0)), len(flat(pa, 1)), len(flat(pb, 0)), len(flat(pb, 1))) < 5:
        return {"diff": None}
    d0 = C.auc(flat(pa, 0), flat(pa, 1)) - C.auc(flat(pb, 0), flat(pb, 1))
    rng = np.random.default_rng(seed); vals = []
    for _ in range(N_BOOT):
        pick = rng.integers(0, len(names), len(names))
        xa = [pa[i] for i in pick]; xb = [pb[i] for i in pick]
        if flat(xa, 0) and flat(xa, 1) and flat(xb, 0) and flat(xb, 1):
            vals.append(C.auc(flat(xa, 0), flat(xa, 1)) - C.auc(flat(xb, 0), flat(xb, 1)))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {"diff": round(float(d0), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3), "clips": len(names),
            "n_pos": [len(flat(pa, 0)), len(flat(pb, 0))], "n_neg": [len(flat(pa, 1)), len(flat(pb, 1))]}


def announced_starts(run: Path, clip: str) -> tuple[list[float], list[float]]:
    """First-sound times (s) of the clip's turns that a bid token announced, and of those none announced."""
    f = run / clip / "turn_cues.jsonl"
    if not f.exists():
        return [], []
    last = {}
    for line in f.read_text().splitlines():
        m = json.loads(line); last[m["turn"]] = m
    ann = [m["onset_ms"] / 1000 for m in last.values() if m["onset_exact"] and m.get("announced")]
    un = [m["onset_ms"] / 1000 for m in last.values() if m["onset_exact"] and not m.get("announced")]
    return ann, un


LABELS_FROM = {"vrm_avatar_moshi_bidcancel_notokens": "vrm_avatar_moshi_bidcancel", "vrm_avatar_moshi_bidcancel_fullbid": "vrm_avatar_moshi_bidcancel",
               "vrm_riki_moshi_bidcancel_notokens": "vrm_riki_moshi_bidcancel",
               "vrm_avatar_moshi_bidcancel_gain16_notokens": "vrm_avatar_moshi_bidcancel", "vrm_avatar_moshi_bidcancel_gain16_tokens": "vrm_avatar_moshi_bidcancel",
               "vrm_avatar_moshi_bidcancel_gain16_fullbid": "vrm_avatar_moshi_bidcancel",
               **{f"vrm_avatar_moshi_bidcancel_{x}": "vrm_avatar_moshi_bidcancel" for x in (
                   "gain16_eyes_notokens", "gain16_eyes_tokens", "gain16_eyes_tokens_end", "gain16_eyes_fullbid_end",
                   "max04_eyes_notokens", "max04_eyes_mouthonly", "max04_eyes_tokens_noend", "max04_fileeyes_tokens", "max04_eyes_tokens")},
               **{f"vrm_riki{x}_moshi_bidcancel_max04_eyes_{y}": "vrm_avatar_moshi_bidcancel" for x in ("", "_aaonly") for y in ("tokens", "notokens")}}


def bid_by_announcement(run: Path, clips: dict) -> dict:
    """The bid questions with the true events limited to announced, or to unannounced, utterances: a true event counts
    as announced when a turn that a bid token opened starts within 0.3 s of it.  The labels come from the run rendered
    with the tokens (`LABELS_FROM`), so runs that share audio are compared on the same events."""
    run = ROOT / LABELS_FROM.get(run.name, run.name)
    out = {}
    for task in ("bid", "bid_short"):
        for label, want in (("announced", True), ("unannounced", False)):
            per = []
            for name, qs in clips.items():
                ann, _ = announced_starts(run, name)
                is_ann = lambda q: any(abs(q["t"] - a) <= 0.3 for a in ann)
                per.append(split(qs, task, keep=(lambda q: is_ann(q) == want)))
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
            out[f"{task}_{label}"] = r
    return out


def announced_ends(run: Path, clip: str) -> list[float]:
    """End times, in seconds, of the turns whose end the model announced with an `<end>` token."""
    f = run / clip / "turn_cues.jsonl"
    last = {}
    if f.exists():
        for line in f.read_text().splitlines():
            m = json.loads(line); t = last.setdefault(m["turn"], {"pred": False})
            t["pred"] |= m.get("end_predicted_ms") is not None; t["end"] = m.get("end_ms"); t["status"] = m["status"]
    return [t["end"] / 1000 for t in last.values() if t["pred"] and t["status"] == "ended" and t.get("end") is not None]


def turn_end_by_announcement(run: Path, clips: dict) -> dict:
    """The two questions of turn end against pause with the true events limited to turn ends the model announced with
    an `<end>` token, or to the others: a turn end counts as announced when such a turn ends within 0.35 s of the
    question's moment or of the stop it refers to.  All pauses are the non-events.  Labels as in `bid_by_announcement`."""
    run = ROOT / LABELS_FROM.get(run.name, run.name)
    out = {}
    for task, off in (("sp-0.3", -0.3), ("sp+0.3", 0.3)):
        for label, want in (("announced", True), ("unannounced", False)):
            per = []
            for name, qs in clips.items():
                e = announced_ends(run, name)
                is_ann = lambda q: any(abs(q["t"] - x) <= 0.35 or abs(q["t"] - off - x) <= 0.35 for x in e)
                per.append(split(qs, task, keep=(lambda q: is_ann(q) == want)))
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
            out[f"{task}_{label}"] = r
    return out


def mouth_trace(run: Path, clips: dict, lanes_of=lambda run, name: run / name / "lanes") -> dict:
    """Mean of the tracker's `mouth_open` at each 0.1 s from 1.5 s before to 0.5 s after the first sound of a long
    utterance (the true events of the bid question), and its mean at the matched listening moments' same offsets."""
    offs = np.arange(-15, 6)
    acc = {1: [], 0: []}
    for name, qs in clips.items():
        d = lanes_of(run, name)
        if not (d / "face.npy").exists():
            continue
        face, meta = L.load(d); v = face[:, meta["features"].index("mouth_open")]; fps = meta["fps"]
        for q in qs:
            if q["task"] != "bid" or not q["scored"]:
                continue
            k = int(round(q["t"] * fps)) + offs
            if k.min() < 0 or k.max() >= len(v):
                continue
            acc[q["y"]].append(v[k])
    m = lambda rows: [None if not np.isfinite(x) else round(float(x), 4) for x in np.nanmean(np.array(rows), 0)] if rows else None
    return {"offset_s": (offs / 10).round(1).tolist(), "before_long_utterance": m(acc[1]), "matched_listening": m(acc[0]), "n": [len(acc[1]), len(acc[0])]}


def eye_trace(run: Path, clips: dict, task: str, lanes_of=lambda run, name: run / name / "lanes") -> dict:
    """Mean of the tracker's eye angle in the head, in degrees (the judge's formula: arcsine of 3.2 times `iris_dx`),
    minus the clip's median, at each 0.1 s from 2 s before to 1.5 s after the event time of a question: for `sp-0.3`
    the stop of the party's speech (true events: turn ends; non-events: pauses), for `bid` the first sound of a long
    utterance (non-events: matched listening moments)."""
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


def mouth_before_onset(run: Path, clips: dict) -> dict:
    """What the tracker reads of the mouth before the first sound of a long utterance (true events of the bid
    question) and at its matched listening moments: mean `mouth_open` over the 0.5 s that end 0.3 s before."""
    vals = {1: [], 0: []}
    for name, qs in clips.items():
        d = run / name / "lanes"
        if not (d / "face.npy").exists():
            continue
        face, meta = L.load(d); v = face[:, meta["features"].index("mouth_open")]; fps = meta["fps"]
        for q in qs:
            if q["task"] != "bid" or not q["scored"]:
                continue
            e = int(round((q["t"] - 0.3) * fps)); w = v[max(0, e - int(0.5 * fps)):e]
            if len(w) and np.isfinite(w).any():
                vals[q["y"]].append(float(np.nanmean(w)))
    return {"before_first_sound": round(float(np.mean(vals[1])), 4) if vals[1] else None, "matched_listening": round(float(np.mean(vals[0])), 4) if vals[0] else None,
            "n": [len(vals[1]), len(vals[0])]}


res = {"runs": {}, "paired": {}}
allclips = {}
for run in RUNS:
    d = ROOT / run
    cl = clips_of(d)
    if not cl:
        continue
    allclips[run] = cl
    r = {"clips": len(cl), "tasks": {t: J.auc_with_interval(list(cl.values()), t, n_boot=N_BOOT) for t in J.TASKS}}
    r["face_found_share_mean"] = round(float(np.mean([json.loads((d / n / "cues.json").read_text())["face_found_share"] for n in cl])), 4)
    if run.startswith("vrm_"):
        r["bid_by_announcement"] = bid_by_announcement(d, cl)
        if "bidcancel" in run:
            r["turn_end_by_announcement"] = turn_end_by_announcement(d, cl)
        r["mouth_open_before_long_utterance"] = mouth_before_onset(d, cl)
        msgs = [json.loads(line) for n in cl for line in (d / n / "turn_cues.jsonl").read_text().splitlines()]
        turns = {}
        for n in cl:
            for line in (d / n / "turn_cues.jsonl").read_text().splitlines():
                m = json.loads(line); turns[(n, m["turn"])] = m
        r["turns"] = {"all": len(turns), "announced": sum(bool(m.get("announced")) for m in turns.values()),
                      "announced_then_spoken": sum(bool(m.get("announced")) and m["onset_exact"] for m in turns.values()),
                      "announced_then_cancelled": sum(bool(m.get("announced")) and m["status"] == "cancelled" for m in turns.values())}
    r["mouth_trace"] = mouth_trace(d, cl)
    r["eye_trace"] = {t: eye_trace(d, cl, t) for t in ("bid", "sp-0.3")}
    res["runs"][run] = r
if (PEOPLE).exists():
    cl = clips_of(PEOPLE)
    people_lanes = lambda run, name: next((x for x in (run / name / "lanes", run / name) if (x / "face.npy").exists()), run / name / "lanes")
    res["runs"]["people"] = {"clips": len(cl), "tasks": {t: J.auc_with_interval(list(cl.values()), t, n_boot=N_BOOT) for t in J.TASKS},
                             "mouth_trace": mouth_trace(PEOPLE, cl, people_lanes),
                             "eye_trace": {t: eye_trace(PEOPLE, cl, t, people_lanes) for t in ("bid", "sp-0.3")}}
for a, b in PAIRS:
    if a in allclips and b in allclips:
        res["paired"][f"{a} minus {b}"] = {t: paired(allclips[a], allclips[b], t) for t in J.TASKS}
        res["paired"][f"{a} minus {b}, announced utterances only"] = {t: paired_announced(a, b, t, allclips) for t in ("bid", "bid_short")}

Path("runs/vrm_moshi_cues").mkdir(parents=True, exist_ok=True)
Path("runs/vrm_moshi_cues/report.json").write_text(json.dumps(res, indent=1))

f = lambda r: "too few" if r.get("auc") is None else f"{r['auc']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] ({r['n_pos']} / {r['n_neg']})"
print("| run | clips | " + " | ".join(J.QUESTION[t] for t in J.TASKS) + " |\n|---|---|" + "---|" * len(J.TASKS))
for run, r in res["runs"].items():
    print(f"| {run} | {r['clips']} | " + " | ".join(f(r["tasks"][t]) for t in J.TASKS) + " |")
print()
for k, v in res["paired"].items():
    print(k, {t: (None if x["diff"] is None else f"{x['diff']:+.3f} [{x['lo']:+.3f}, {x['hi']:+.3f}]") for t, x in v.items()})
print()
for run, r in res["runs"].items():
    tr = r.get("mouth_trace")
    if tr and tr["before_long_utterance"]:
        print(f"mouth trace {run} (n {tr['n']}):", dict(zip(tr["offset_s"], tr["before_long_utterance"])), "| listening mean", round(float(np.mean(tr["matched_listening"])), 4))
print()
for run, r in res["runs"].items():
    if "bid_by_announcement" in r:
        print(run, "turns", r["turns"], "| mouth", r["mouth_open_before_long_utterance"], "| found", r["face_found_share_mean"])
        print("   ", {k: f(v) for k, v in r["bid_by_announcement"].items()})
        if "turn_end_by_announcement" in r:
            print("   ", {k: f(v) for k, v in r["turn_end_by_announcement"].items()})
