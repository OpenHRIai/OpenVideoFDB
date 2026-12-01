"""Render the simulated Unitree G1 for an audio-only Moshi run, so the cue judge can score a body without a face.

The G1 counterpart of `scripts/vrm_render.py`, with the same inputs and the same clock (offline replay, network
delay 0, sound lag 0; not the live path). Per clip, the model's tokens and audio go through the server's token
turn-cue generator, and the web client's cue tracker, kinesics realizer, G1 adapter (mapping table), robot loop
(limiter, MuJoCo stand-in controller with the pelvis held) and robot view draw the robot, in a headless Chromium
page stepped through clip time (`scripts/g1_render/`).

    KINESICS=/path/to/pipecat-kinesics uv run python scripts/g1_render.py runs_nv/moshi_human_cancel_a2a \
        runs_nv/g1_turn_bend_moshi_bidcancel_tokens --g1map turn_bend --mode tokens

    ... scripts/g1_render.py poses OUT_DIR --g1map turn_bend      # the known-pose pictures for a body reader

Writes per clip `agent.mp4` (640 x 480, 30 pictures per second, with the audio), `agent.wav`, `run.json`,
`events.jsonl`, `turn_cues.jsonl` and `kinesics.json`. The last holds, per picture, the angles the mapped joints
reached in the simulation. They are **not** an input to any score (scores read the video only); they are kept to
check a body reader against on moving video.
"""
import argparse
import asyncio
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zlib
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vrm_render as V  # noqa: E402

FPS, SR = V.FPS, V.SR


async def new_page(browser, url: str, a):
    ctx = await browser.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=1)
    page = await ctx.new_page()
    page._push = None

    async def push(frames):
        await page._push(frames)

    await page.expose_function("pushFrames", push)
    page.on("pageerror", lambda e: print("page error:", e, flush=True))
    await page.goto(url)
    info = await page.evaluate("() => window.__ready")
    return ctx, page, info


async def worker(browser, url: str, jobs: asyncio.Queue, a, tg, log: list):
    ctx, page, info = await new_page(browser, url, a)
    log.append(info)
    while True:
        try:
            name, src, dst = jobs.get_nowait()
        except asyncio.QueueEmpty:
            break
        t0 = time.time()
        try:
            run = json.loads((src / "run.json").read_text())
            pcm, sr = sf.read(src / "agent.wav", dtype="int16")
            assert sr == SR and pcm.ndim == 1, (sr, pcm.shape)
            tokens = np.load(src / "tokens.npy")
            cues = V.cue_messages(tg, tokens, pcm, run["meta"].get("lead_steps") or 8, a.mode)
            frames = int(np.ceil(len(pcm) / SR * FPS))
            spec = {"cues": cues, "frames": frames, "seed": zlib.crc32(name.encode()) & 0xFFFF, "setting": a.setting, "batch": 30}
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / "agent.wav", dst / "agent.wav")
            shutil.copyfile(src / "events.jsonl", dst / "events.jsonl")
            (dst / "turn_cues.jsonl").write_text("".join(json.dumps(m) + "\n" for m in cues))
            res = await V.render_clip(page, spec, dst / "agent.wav", dst / "agent.mp4")
            (dst / "kinesics.json").write_text(json.dumps({
                "seed": spec["seed"], "mode": a.mode, "setting": a.setting, "moves": res["moves"],
                "note": "angles the mapped joints reached in the simulation, degrees from rest; not read by any score",
                "reached_columns": res["joints"], "reached_per_picture": res["shown"]}))
            run.update(provider="moshi_offline+g1", mode="a2av", agent_audio_path=str(dst / "agent.wav"),
                       agent_video_path=str(dst / "agent.mp4"), events_path=str(dst / "events.jsonl"))
            run["meta"] = {**run["meta"], "video": {"renderer": "scripts/g1_render.py", "cue_mode": a.mode, "body": "unitree_g1",
                                                    "mapping": info["mapping"], "setting": a.setting, "fps": FPS,
                                                    "cue_messages": len(cues), "source_run": str(src.parent)}}
            (dst / "run.json").write_text(json.dumps(run, indent=1))
            print(f"{name}: {frames} pictures, {len(cues)} cue messages, {time.time() - t0:.1f} s", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{name}: FAILED {type(e).__name__}: {e}", flush=True)
            log.append({"failed": name, "error": f"{type(e).__name__}: {e}"})
    await ctx.close()


def serve(kin: Path) -> tuple[ThreadingHTTPServer, str]:
    V.Handler.roots = [HERE / "g1_render" / "dist", kin / "web" / "public"]
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(V.Handler))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/index.html"


def kinesics_state(kin: Path) -> dict:
    rev = subprocess.run(["git", "-C", str(kin), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = [x for x in subprocess.run(["git", "-C", str(kin), "status", "--short"], capture_output=True, text=True).stdout.split("\n") if x]
    return {"kinesics_commit": rev, "kinesics_uncommitted": dirty,
            "mappings_sha1": hashlib.sha1((kin / "web" / "src" / "kinesics" / "mappings.json").read_bytes()).hexdigest(),
            "generator_sha1": hashlib.sha1((kin / "server" / "turncue" / "token_generator.py").read_bytes()).hexdigest()}


async def poses(a):
    """Known-pose pictures: waist turn and bend held one after another, with the angles the body reached."""
    kin, out = Path(a.kinesics), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    turns = [-24, -20, -16, -12, -8, -4, 4, 8, 12, 16, 20, 24]
    bends = [-6, -3, 3, 6, 9, 12, 16, 20, 24]
    want = [{}] + [{"waist_yaw_joint": y} for y in turns] + [{"waist_pitch_joint": p} for p in bends] \
        + [{"waist_yaw_joint": y, "waist_pitch_joint": p} for y in (-20, -10, 10, 20) for p in (5, 10, 16)] + [{}]
    httpd, url = serve(kin)
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
        ctx, page, info = await new_page(browser, f"{url}?g1map={a.g1map}", a)
        n = {"i": 0}

        async def push(frames):
            for f in frames:
                (out / f"pose_{n['i']:03d}.jpg").write_bytes(base64.b64decode(f.split(",", 1)[1])); n["i"] += 1

        page._push = push
        reached = await page.evaluate("poses => window.renderPoses(poses)", want)
        await browser.close()
    httpd.shutdown()
    rows = [{"file": f"pose_{i:03d}.jpg", "asked": w, "reached": r,
             "actual": [r.get("waist_yaw_joint", 0.0), r.get("waist_pitch_joint", 0.0), r.get("right_shoulder_pitch_joint", 0.0), r.get("right_elbow_joint", 0.0)]}
            for i, (w, r) in enumerate(zip(want, reached))]
    (out / "poses.json").write_text(json.dumps(rows, indent=1))
    (out / "render_meta.json").write_text(json.dumps({"page": info, "size": [a.width, a.height], **kinesics_state(kin)}, indent=1))
    print(f"{len(rows)} poses written to {out}")


async def clips(a):
    kin = Path(a.kinesics)
    tg = V.load_generator(kin)
    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in Path(a.manifest).read_text().splitlines() if line.strip()]
    rows = [r for r in rows if r["bucket"] == a.bucket]
    (out / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    jobs: asyncio.Queue = asyncio.Queue()
    missing = []
    for r in rows:
        name = next((n for n in (f"{r['clip_id']}__{a.bucket}", r["clip_id"]) if (src / n / "tokens.npy").exists()), None)
        if name is None:
            missing.append(r["clip_id"]); continue
        if (out / name / "agent.mp4").exists() and not a.force:
            continue
        jobs.put_nowait((name, src / name, out / name))
        if a.limit and jobs.qsize() >= a.limit:
            break
    print(f"{len(rows)} rows, {jobs.qsize()} to render, {len(missing)} without a source clip", flush=True)
    httpd, url = serve(kin)
    from playwright.async_api import async_playwright
    log: list = []
    t0 = time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
        await asyncio.gather(*[worker(browser, f"{url}?g1map={a.g1map}" + ("&direct=1" if a.direct else ""), jobs, a, tg, log) for _ in range(a.workers)])
        await browser.close()
    httpd.shutdown()
    (out / "render_meta.json").write_text(json.dumps({
        "source_run": str(src), "cue_mode": a.mode, "body": "unitree_g1", "g1map": a.g1map, "dynamics": "none: joint targets drawn directly" if a.direct else "limiter and MuJoCo stand-in controller, pelvis held", "setting": a.setting, "size": [a.width, a.height],
        "fps": FPS, "page": next((x for x in log if "failed" not in x), None), **kinesics_state(kin),
        "failed": [x for x in log if "failed" in x], "seconds": round(time.time() - t0, 1),
        "path": "offline, frame-stepped; live client modules and token generator; network delay 0, sound lag 0"}, indent=1))
    print(f"done in {time.time() - t0:.0f} s; failed: {sum('failed' in x for x in log)}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="a Moshi run folder, or the word `poses`")
    ap.add_argument("out")
    ap.add_argument("--mode", choices=["tokens", "no-tokens"], default="tokens")
    ap.add_argument("--g1map", default="turn_bend")
    ap.add_argument("--direct", action="store_true", help="draw the joint targets as they are: no limiter, no servos, no physics")
    ap.add_argument("--manifest", default="manifest/nvidia_test.jsonl"); ap.add_argument("--bucket", default="generation")
    ap.add_argument("--kinesics", default=os.environ.get("KINESICS", "")); ap.add_argument("--setting", default="video_call")
    ap.add_argument("--width", type=int, default=640); ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    assert (Path(a.kinesics) / "web" / "public" / "g1").exists(), "give --kinesics (a pipecat-kinesics checkout with the G1 model fetched)"
    assert (HERE / "g1_render" / "dist" / "index.html").exists(), "build the page first (scripts/g1_render/vite.config.mjs)"
    asyncio.run(poses(a) if a.src == "poses" else clips(a))


if __name__ == "__main__":
    main()
