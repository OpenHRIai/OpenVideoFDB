"""Render a VRM avatar for an audio-only Moshi run, so the cue judge can score its face.

A run of `scripts/moshi_videofdb_modal.py` holds, per clip, the audio Moshi said (`agent.wav`) and its tokens
per 80 ms step (`tokens.npy`).  This script turns each clip into `agent.mp4` with the components of the live
path of pipecat-kinesics, unchanged:

1. `turncue.token_generator.TokenTurnCueGenerator` (server side) reads the text token and the audio of every
   step and emits the `bot-turn-cue` messages the bot would send.
2. The web client's cue tracker, kinesics realizer (measured profiles), VRM adapter (mapping table) and avatar
   view draw the avatar from those messages and from the loudness of the audio (the lip movement), in a
   headless Chromium page stepped through clip time (`scripts/vrm_render/`).

What is not the live path: no Pipecat pipeline, no WebRTC and no real-time clock.  A message arrives at the
moment it is sent and the sound is heard at the time the message gives (network delay 0, sound lag 0).

Modes (which messages the client gets):
  tokens      the generator's messages as they are.  Since 2026-11-30 the generator sets `text_started` on a bid,
              as the cascaded path does on a reply's first text, so the realizer plans its whole bid (mouth, eyes,
              head, blink) on the token
  no-tokens   the action tokens are removed before the generator: every turn is one no bid announced
  mouth-only  the generator's messages with `text_started` cleared on a bid: the client's behaviour before that
              change, in which a bid token moved the mouth alone and the rest of the bid waited for the first sound
  full-bid    `text_started` set on a bid by this script: for a generator from before the change; now equal to `tokens`

    KINESICS=/path/to/pipecat-kinesics uv run python scripts/vrm_render.py runs_nv/moshi_human_cancel_a2a \
        runs_nv/vrm_moshi_human_cancel --mode tokens

Writes per clip `agent.mp4` (640 x 480, 30 pictures per second, with the audio), `agent.wav`, `run.json`,
`events.jsonl`, `turn_cues.jsonl` (the messages), `kinesics.json` (the movements the realizer started and the
mouth, gaze and blink shown per picture), and `<out>/manifest.jsonl` (the generation rows) and `render_meta.json`.
"""

import argparse
import asyncio
import base64
import importlib.util
import json
import os
import shutil
import sys
import threading
import time
import types
import zlib
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
FPS, SIM_HZ, STEP_MS, SR = 30, 60, 80.0, 16000
PAD_ID = 3


def load_generator(kinesics: Path):
    """The token turn-cue generator, loaded without the package's Pipecat stages."""
    pkg = types.ModuleType("turncue"); pkg.__path__ = [str(kinesics / "server" / "turncue")]
    sys.modules["turncue"] = pkg
    for name in ("generator", "token_generator"):
        spec = importlib.util.spec_from_file_location(f"turncue.{name}", kinesics / "server" / "turncue" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec); sys.modules[f"turncue.{name}"] = mod; spec.loader.exec_module(mod)
    return sys.modules["turncue.token_generator"]


def cue_messages(tg, tokens: np.ndarray, pcm: np.ndarray, lead_steps: int, mode: str, use_end_token: bool = False,
                 no_end_token: bool = False) -> list[dict]:
    """The messages of one clip.  `now_ms` is the send time of the step that produced the message.

    Since 2026-11-30 the generator gives the model's predicted end (the `<end>` token) as `end_ms` while the turn is
    still `speaking`, so the client's realizer plans its yield (eyes return, mouth closes) on the token.
    `no_end_token` takes that prediction out again: the behaviour before the change, in which the realizer learnt of
    an end only after it.  `use_end_token` puts it in for a generator from before the change; it does nothing now."""
    actions = {tg.LONG_ID, tg.SHORT_ID, tg.END_ID, tg.PAUSE_ID, tg.CANCEL_ID}
    gen = tg.TokenTurnCueGenerator(lead_steps=lead_steps, sample_rate=SR)
    n = int(SR * STEP_MS / 1000)
    out = []
    for s in range(tokens.shape[1]):
        tok = int(tokens[0, s])
        if tok < 0 or (mode == "no-tokens" and tok in actions):
            tok = PAD_ID
        chunk = pcm[s * n:(s + 1) * n]
        if len(chunk) < n:
            chunk = np.concatenate([chunk, np.zeros(n - len(chunk), np.int16)])
        speech = types.SimpleNamespace(context=types.SimpleNamespace(agent_tokens=np.array([tok]), audio_send_ms=s * STEP_MS), pcm_out=chunk)
        tags, _ = gen.step(speech)
        for m in tags:
            m = {**m, "now_ms": s * STEP_MS}
            if mode == "full-bid" and m.get("announced") and m["status"] == "preparing":
                m["text_started"] = True
            if mode == "mouth-only" and m.get("announced") and m["status"] == "preparing":
                m["text_started"] = False
            if use_end_token and m["status"] == "speaking" and m.get("end_ms") is None and m.get("end_predicted_ms") is not None:
                m["end_ms"] = m["end_predicted_ms"]
            if no_end_token and m["status"] == "speaking" and m.get("end_ms") is not None and m.get("end_ms") == m.get("end_predicted_ms"):
                m["end_ms"] = None
            out.append(m)
    return out


def loudness(pcm: np.ndarray, steps: int) -> list[float]:
    """What the client's level meter reads at each 60 Hz step: RMS of the 10 ms before it (full scale = 1)."""
    x = pcm.astype(np.float64) / 32768.0
    w = SR // 100
    out = []
    for j in range(steps):
        e = int(round(j * SR / SIM_HZ))
        seg = x[max(0, e - w):e]
        out.append(round(float(np.sqrt((seg ** 2).mean())), 5) if len(seg) else 0.0)
    return out


class Handler(SimpleHTTPRequestHandler):
    """The built page, and the model and texture decoder from the client's public folder."""
    roots: list[Path] = []

    def translate_path(self, path):
        rel = path.split("?", 1)[0].lstrip("/") or "index.html"
        for r in self.roots:
            if (r / rel).is_file():
                return str(r / rel)
        return str(self.roots[0] / rel)

    def log_message(self, *a):
        pass


async def render_clip(page, spec: dict, wav: Path, dst: Path) -> dict:
    tmp = dst.with_suffix(".part.mp4")
    ff = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
        "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "96k", str(tmp), stdin=asyncio.subprocess.PIPE)
    state = {"n": 0}

    async def push(frames):
        for f in frames:
            ff.stdin.write(base64.b64decode(f.split(",", 1)[1]))
        state["n"] += len(frames)
        await ff.stdin.drain()

    page._push = push
    res = await page.evaluate("spec => window.renderClip(spec)", spec)
    ff.stdin.close()
    if await ff.wait() != 0 or state["n"] != spec["frames"]:
        raise RuntimeError(f"ffmpeg failed or frames missing ({state['n']} of {spec['frames']})")
    tmp.rename(dst)
    return res


async def worker(browser, url: str, jobs: asyncio.Queue, a, tg, log: list):
    ctx = await browser.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=1)
    page = await ctx.new_page()
    page._push = None

    async def push(frames):
        await page._push(frames)

    await page.expose_function("pushFrames", push)
    page.on("pageerror", lambda e: print("page error:", e, flush=True))
    await page.goto(url)
    info = await page.evaluate("() => window.__ready")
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
            cues = cue_messages(tg, tokens, pcm, run["meta"].get("lead_steps") or 8, a.mode, a.use_end_token, a.no_end_token)
            frames = int(np.ceil(len(pcm) / SR * FPS))
            spec = {"cues": cues, "level": loudness(pcm, frames * SIM_HZ // FPS), "frames": frames,
                    "seed": zlib.crc32(name.encode()) & 0xFFFF, "setting": a.setting, "batch": 30}
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / "agent.wav", dst / "agent.wav")
            shutil.copyfile(src / "events.jsonl", dst / "events.jsonl")
            (dst / "turn_cues.jsonl").write_text("".join(json.dumps(m) + "\n" for m in cues))
            res = await render_clip(page, spec, dst / "agent.wav", dst / "agent.mp4")
            (dst / "kinesics.json").write_text(json.dumps({
                "seed": spec["seed"], "mode": a.mode, "setting": a.setting, "moves": res["moves"],
                "shown_columns": ["mouth opening shown (0 to 1)", "eyes away (0 to 1)", "head away (0 to 1)", "blink (0 to 1)"],
                "shown_per_picture": res["shown"]}))
            run.update(provider="moshi_offline+vrm", mode="a2av", agent_audio_path=str(dst / "agent.wav"),
                       agent_video_path=str(dst / "agent.mp4"), events_path=str(dst / "events.jsonl"))
            run["meta"] = {**run["meta"], "video": {"renderer": "scripts/vrm_render.py", "cue_mode": a.mode, "vrm": a.vrm,
                                                    "mapping": info["mapping"], "setting": a.setting, "fps": FPS,
                                                    "cue_messages": len(cues), "source_run": str(src.parent)}}
            (dst / "run.json").write_text(json.dumps(run, indent=1))
            print(f"{name}: {frames} pictures, {len(cues)} cue messages, {time.time() - t0:.1f} s", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{name}: FAILED {type(e).__name__}: {e}", flush=True)
            log.append({"failed": name, "error": f"{type(e).__name__}: {e}"})
    await ctx.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--mode", choices=["tokens", "no-tokens", "mouth-only", "full-bid"], default="tokens")
    ap.add_argument("--manifest", default="manifest/nvidia_test.jsonl")
    ap.add_argument("--bucket", default="generation")
    ap.add_argument("--kinesics", default=os.environ.get("KINESICS", ""))
    ap.add_argument("--vrm", default="riki_minami"); ap.add_argument("--setting", default="video_call")
    ap.add_argument("--width", type=int, default=640); ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--camx", default="", help="camera x in metres (client view: -0.2; 0 = frontal)")
    ap.add_argument("--camz", default="", help="camera distance in metres (client view: 0.52)")
    ap.add_argument("--vrm-dir", default="", help="another folder to look for <vrm>.vrm in")
    ap.add_argument("--mouth-gain", default="", help="gain from the resting mouth posture to the open-mouth expression (default: the client's table)")
    ap.add_argument("--mouth-max", default="", help="upper limit of the resting mouth posture, or `none` (default: the client's table)")
    ap.add_argument("--mouth-set", default="", help="the expressions driven as the open mouth, for example aa (default: the client's table for the model)")
    ap.add_argument("--eye-direct", action="store_true", help="accepted for older commands; the client now always turns the eyeballs by the asked angle")
    ap.add_argument("--eye-file-maps", action="store_true",
                    help="put the model's own range maps on eye rotation back (the client's eye drawing before 2026-11-30: about a ninth of the asked angle)")
    ap.add_argument("--use-end-token", action="store_true", help="for a generator from before 2026-11-30: the realizer plans its yield on the model's <end> token")
    ap.add_argument("--no-end-token", action="store_true", help="the realizer does not get the model's predicted end (the behaviour before 2026-11-30)")
    ap.add_argument("--workers", type=int, default=3); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    kin = Path(a.kinesics)
    assert (kin / "web" / "public").is_dir(), "give --kinesics (a pipecat-kinesics checkout)"
    assert (HERE / "vrm_render" / "dist" / "index.html").exists(), "build the page first (scripts/vrm_render/vite.config.mjs)"
    tg = load_generator(kin)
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

    Handler.roots = [HERE / "vrm_render" / "dist", kin / "web" / "public"] + ([Path(a.vrm_dir)] if a.vrm_dir else [])
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html?vrm={a.vrm}" + (f"&camx={a.camx}" if a.camx else "") + (f"&camz={a.camz}" if a.camz else "") + (f"&mouthgain={a.mouth_gain}" if a.mouth_gain else "") + (f"&mouthmax={a.mouth_max}" if a.mouth_max else "") + ("&eyemap=file" if a.eye_file_maps else "") + (f"&mouthset={a.mouth_set}" if a.mouth_set else "")

    from playwright.async_api import async_playwright
    log: list = []
    t0 = time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
        await asyncio.gather(*[worker(browser, url, jobs, a, tg, log) for _ in range(a.workers)])
        await browser.close()
    httpd.shutdown()
    import subprocess
    rev = subprocess.run(["git", "-C", str(kin), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(kin), "status", "--short"], capture_output=True, text=True).stdout.split("\n")
    import hashlib
    (out / "render_meta.json").write_text(json.dumps({
        "source_run": str(src), "cue_mode": a.mode, "vrm": a.vrm, "setting": a.setting, "size": [a.width, a.height], "fps": FPS,
        "mouth_gain": a.mouth_gain or "client table", "mouth_max": a.mouth_max or "client table", "mouth_line_used": next((x.get("mouthLine") for x in log if "failed" not in x), None), "mouth_expressions_used": next((x.get("mouthExpressions") for x in log if "failed" not in x), None), "eye_map": "the model's range maps (--eye-file-maps)" if a.eye_file_maps else "eyeballs turn by the asked angle", "eye_range_maps_used": next((x.get("eyeMap") for x in log if "failed" not in x), None), "end_token": "removed (--no-end-token)" if a.no_end_token else "as the generator sends it (use_end_token: %s)" % a.use_end_token,
        "generator_sha1": hashlib.sha1((kin / "server" / "turncue" / "token_generator.py").read_bytes()).hexdigest(), "kinesics_uncommitted": dirty, "camera": {"x_m": a.camx or "client view (-0.2)", "z_m": a.camz or "client view (0.52)"}, "kinesics_commit": rev, "missing_source_clips": missing, "pages": [x for x in log if "failed" not in x],
        "failed": [x for x in log if "failed" in x], "seconds": round(time.time() - t0, 1),
        "path": "offline, frame-stepped; live client modules and token generator; network delay 0, sound lag 0"}, indent=1))
    print(f"done in {time.time() - t0:.0f} s; failed: {sum('failed' in x for x in log)}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
