"""Record the VRM avatar of pipecat-kinesics on the live path, one session per clip, for the cue judge.

The live path: the dualplex bot (`v0/server/bot.py`, Pipecat, Moshi with action tokens on a GPU) reached over WebRTC
by the pipecat-kinesics web page in Chrome.  This script is the driver, as `ovfdb/harness/providers/playwright_avatar.py`
is for the commercial avatars: per clip it opens the page, puts the clip's recorded user in place of the microphone,
connects, and records what the page shows and plays.

Per clip:
1. The page is opened with `?body=avatar&vrm=<model>&timeline=0` in a 1045 by 480 window, which makes the avatar's
   canvas 640 by 480 (the offline renders' size).  Nothing of the page is changed; a script injected before the
   page's own (a) answers `getUserMedia` with a stream this driver feeds, (b) keeps a handle on the peer connection
   and (c) notes every `bot-turn-cue` message with its arrival time on the page's clock.
2. Connect is clicked.  When the page logs "bot ready", the clip starts to play into the microphone stream and, in
   the same script task, a MediaRecorder starts on the avatar's canvas (30 pictures per second) and the bot's audio
   track as received.  Clip time 0 is therefore the start of the recording (see `clip_start_minus_recorder_ms`).
3. After the clip and a tail of silence the recording stops and the page disconnects.  The bot's own record of the
   session (both audio tracks, every speech step with its token, every cue message) is copied from `--sessions-dir`.

Written per clip under `<out>/<run folder>/`: `agent.webm` (as recorded), `agent.mp4` (frame times passed through),
`agent.wav` (16 kHz, cut or padded to clip plus tail), `client_cues.jsonl` (cue messages as they arrived),
`page.json` (timing of the session on the page: pictures drawn per second, recorder and clip start, the page's log),
`server/` (the bot's session record), `run.json`, `events.jsonl`; and `<out>/manifest.jsonl`, `<out>/live_meta.json`.

    uv run python scripts/vrm_live_record.py runs_nv/vrm_live_bidcancel --bot-url-file <file> --sessions-dir <dir> \
        --model-name lead8-drop0-human-cancel --kinesics <pipecat-kinesics>

A clip that already has `run.json` is skipped, so an interrupted run is continued by the same command.
"""

import argparse
import asyncio
import base64
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SR = 16000
VIEW_W, VIEW_H, PANEL_W = 640, 480, 405      # the page's side panel and the pane's border take 405 pixels on the right
FPS = 30
READY_S, SERVER_RECORD_S = 60.0, 45.0
MIN_FPS = 25.0                               # a session whose page drew fewer pictures per second is marked

INIT_JS = r"""
(() => {
  const R = (window.__live = { cues: [], pcs: [], raf: [], log: [] });
  // (a) the microphone: a stream this driver feeds with the clip
  const ctx = new AudioContext({ sampleRate: 48000 });
  const dest = ctx.createMediaStreamDestination();
  const realGUM = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = async (c) => { await ctx.resume(); return c && c.audio ? dest.stream.clone() : realGUM(c); };
  const realEnum = navigator.mediaDevices.enumerateDevices.bind(navigator.mediaDevices);
  navigator.mediaDevices.enumerateDevices = async () => [
    ...(await realEnum()).filter((d) => d.kind !== 'audioinput'),
    { deviceId: 'default', groupId: 'clip', kind: 'audioinput', label: 'recorded user', toJSON() { return { ...this }; } },
  ];
  R.loadClip = async (url) => {
    const buf = await ctx.decodeAudioData(await (await fetch(url)).arrayBuffer());
    R.clip = buf; return buf.duration;
  };
  // (b) the peer connection, (c) the cue messages as they arrive
  const RealPC = window.RTCPeerConnection;
  const note = (ch) => ch.addEventListener('message', (e) => {
    if (typeof e.data === 'string' && e.data.includes('bot-turn-cue')) R.cues.push([Math.round(performance.now() * 10) / 10, e.data]);
  });
  window.RTCPeerConnection = function (...args) {
    const pc = new RealPC(...args); R.pcs.push(pc);
    const make = pc.createDataChannel.bind(pc);
    pc.createDataChannel = (...a) => { const ch = make(...a); note(ch); return ch; };
    pc.addEventListener('datachannel', (e) => note(e.channel));
    return pc;
  };
  window.RTCPeerConnection.prototype = RealPC.prototype;
  // pictures drawn per second, counted from the browser's own frame callbacks
  let n = 0, t0 = performance.now();
  const tick = (t) => { n++; if (t - t0 >= 1000) { R.raf.push([Math.round(t), n]); n = 0; t0 = t; } requestAnimationFrame(tick); };
  requestAnimationFrame(tick);

  R.start = () => {
    const pc = R.pcs[R.pcs.length - 1];
    const audio = pc.getReceivers().map((r) => r.track).find((t) => t && t.kind === 'audio');
    const canvas = window.__kinesics.avatar.renderer.domElement;
    const stream = new MediaStream([...canvas.captureStream(%FPS%).getVideoTracks(), audio]);
    const type = ['video/webm;codecs=vp8,opus', 'video/webm'].find((t) => MediaRecorder.isTypeSupported(t));
    const rec = (R.rec = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 4000000, audioBitsPerSecond: 128000 }));
    R.chunks = 0;
    rec.ondataavailable = async (e) => {
      if (!e.data.size) return;
      const bytes = new Uint8Array(await e.data.arrayBuffer());
      let s = ''; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      await window.__pushChunk(btoa(s)); R.chunks++;
    };
    rec.onstart = () => { R.recStarted = performance.now(); };
    const src = ctx.createBufferSource(); src.buffer = R.clip; src.connect(dest);
    R.recStartCalled = performance.now();
    rec.start(1000);
    src.start();
    R.clipStart = performance.now();
    R.ctxLatency = { base: ctx.baseLatency, output: ctx.outputLatency, state: ctx.state };
    return { type, canvas: [canvas.width, canvas.height] };
  };
  R.stop = () => new Promise((resolve) => {
    R.rec.onstop = () => setTimeout(() => resolve({
      recStartCalled: R.recStartCalled, recStarted: R.recStarted, clipStart: R.clipStart, stopped: performance.now(),
      chunks: R.chunks, raf: R.raf, ctx: R.ctxLatency, cueLagMs: localStorage.getItem('kinesics.cueLagMs'),
    }), 300);
    R.rec.stop();
  });
})();
""".replace("%FPS%", str(FPS))


def wait_http(url: str, limit_s: float) -> None:
    end = time.time() + limit_s
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    raise SystemExit(f"nothing answers at {url}")


def start_vite(kinesics: Path, bot_url: str, port: int, log: Path) -> subprocess.Popen:
    env = {**os.environ, "BOT_URL": bot_url}
    proc = subprocess.Popen(["npm", "--prefix", str(kinesics / "web"), "run", "dev", "--", "--port", str(port), "--strictPort"],
                            env=env, stdout=log.open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    wait_http(f"http://localhost:{port}/", 60)
    return proc


def convert(webm: Path, mp4: Path, wav: Path, seconds: float) -> dict:
    """agent.mp4 with the WebM's own frame times (as `_webm_to_mp4` of the avatar recorder, without rescaling), and
    agent.wav at 16 kHz cut or padded with silence to `seconds`."""
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-fflags", "+genpts", "-i", str(webm), "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                        "-fps_mode", "vfr", "-enc_time_base", "1:1000", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(mp4)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg (mp4): {r.stderr[-300:]}")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le",
                        str(wav)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg (wav): {r.stderr[-300:]}")
    pcm, sr = sf.read(wav, dtype="int16")
    n = int(round(seconds * SR))
    recorded_s = len(pcm) / sr
    pcm = pcm[:n] if len(pcm) >= n else np.concatenate([pcm, np.zeros(n - len(pcm), np.int16)])
    sf.write(wav, pcm, SR, subtype="PCM_16")
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(mp4)],
                           capture_output=True, text=True)
    pts = np.array([float(x.strip(",")) for x in probe.stdout.split() if x.strip(",")])
    gaps = np.diff(pts) if len(pts) > 1 else np.array([0.0])
    return {"audio_recorded_s": round(recorded_s, 3), "video_frames": int(len(pts)),
            "video_first_s": round(float(pts[0]), 3) if len(pts) else None, "video_last_s": round(float(pts[-1]), 3) if len(pts) else None,
            "video_fps": round(len(pts) / max(pts[-1] - pts[0], 1e-3), 2) if len(pts) > 1 else 0.0,
            "video_gap_max_ms": round(float(gaps.max()) * 1000, 1), "video_gaps_over_100ms": int((gaps > 0.1).sum())}


def new_server_session(sessions: Path, before: set[str], limit_s: float) -> Path | None:
    """The folder of the session that just ended, once all of its files have arrived (they are sent one by one:
    the folder counts as complete when it is closed, holds both audio tracks and has not grown for 4 seconds)."""
    end = time.time() + limit_s
    sizes: dict[str, tuple[int, float]] = {}
    while time.time() < end:
        for d in sorted(sessions.iterdir()) if sessions.exists() else []:
            meta = d / "session.json"
            if d.name in before or not meta.exists():
                continue
            try:
                closed = json.loads(meta.read_text()).get("closed")
            except Exception:  # noqa: BLE001
                continue
            if not (closed and (d / "agent.wav").exists() and (d / "user.wav").exists()):
                continue
            total = sum(f.stat().st_size for f in d.iterdir() if f.is_file())
            seen = sizes.get(d.name)
            if seen is None or seen[0] != total:
                sizes[d.name] = (total, time.time())
            elif time.time() - seen[1] >= 4.0:
                return d
        time.sleep(1.0)
    return None


async def record_clip(ctx, base: str, sample, dst: Path, a, sessions: Path | None) -> dict:
    tail_s, clip_s = a.tail_s, float(sample.duration_s)
    dst.mkdir(parents=True, exist_ok=True)
    before = {d.name for d in sessions.iterdir()} if sessions and sessions.exists() else set()
    page = await ctx.new_page()
    console: list[str] = []
    page.on("console", lambda m: console.append(f"{time.time():.3f} {m.text}"))
    page.on("pageerror", lambda e: console.append(f"{time.time():.3f} PAGE ERROR {e}"))
    webm = dst / "agent.webm"
    out = webm.open("wb")

    async def push(b64: str) -> None:
        out.write(base64.b64decode(b64))

    await page.expose_function("__pushChunk", push)
    clip_bytes = Path(sample.user_audio_path).read_bytes()
    await page.route("**/__clip.wav", lambda route: route.fulfill(body=clip_bytes, content_type="audio/wav"))
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    try:
        await page.goto(f"{base}/?body=avatar&vrm={a.vrm}&timeline=0")
        await page.wait_for_function("() => window.__kinesics && /^VRM loaded/.test(window.__kinesics.avatar.status || '')", timeout=60000)
        loaded_s = await page.evaluate("() => window.__live.loadClip('/__clip.wav')")
        await page.wait_for_timeout(1500)                      # the camera framing and the first pictures
        t_connect = time.time()
        await page.click("#connect")
        await page.wait_for_function("() => document.getElementById('log').textContent.includes('bot ready')", timeout=READY_S * 1000)
        ready_s = time.time() - t_connect
        info = await page.evaluate("() => window.__live.start()")
        await page.wait_for_timeout(int((clip_s + tail_s) * 1000))
        t = await page.evaluate("() => window.__live.stop()")
        cues = await page.evaluate("() => window.__live.cues")
        page_log = await page.evaluate("() => document.getElementById('log').textContent")
        await page.click("#connect")                           # disconnect
        await page.wait_for_timeout(1500)
    finally:
        out.close()
        await page.close()

    conv = convert(webm, dst / "agent.mp4", dst / "agent.wav", clip_s + tail_s)
    raf = [n for ms, n in t["raf"] if t["clipStart"] <= ms <= t["stopped"]]
    page_fps = {"median": float(np.median(raf)) if raf else 0.0, "min": int(min(raf)) if raf else 0,
                "seconds_under_25": int(sum(n < MIN_FPS for n in raf)), "seconds": len(raf)}
    (dst / "client_cues.jsonl").write_text("".join(json.dumps({"page_ms": ms, "clip_s": round((ms - t["clipStart"]) / 1000, 4),
                                                             "message": json.loads(m)}) + "\n" for ms, m in cues))
    timing = {"connect_to_bot_ready_s": round(ready_s, 2),
              "clip_start_minus_recorder_ms": round(t["clipStart"] - t["recStartCalled"], 2),
              "recorder_onstart_minus_call_ms": round((t.get("recStarted") or t["recStartCalled"]) - t["recStartCalled"], 2),
              "clip_loaded_s": round(loaded_s, 3), "recorder": info, "page_pictures_per_second": page_fps,
              "audio_context": t["ctx"], "cue_lag_ms_stored": t["cueLagMs"], "cue_messages": len(cues), **conv}
    (dst / "page.json").write_text(json.dumps({**timing, "raf_per_second": t["raf"], "page_log": page_log, "console": console}, indent=1))

    server = None
    if sessions:
        src = new_server_session(sessions, before, SERVER_RECORD_S)
        if src:
            shutil.copytree(src, dst / "server", dirs_exist_ok=True)
            server = src.name
    errors = []
    if page_fps["median"] < MIN_FPS:
        errors.append(f"page drew {page_fps['median']:.0f} pictures per second (median)")
    if sessions and not server:
        errors.append("no server session record arrived")
    (dst / "events.jsonl").write_text(json.dumps({"type": "start", "t": 0.0, "n_bytes": 0, "mode": "a2av", "provider": a.provider,
                                                  "clip_s": clip_s}) + "\n")
    run = {"clip_id": sample.clip_id, "provider": a.provider, "mode": "a2av", "agent_audio_path": str(dst / "agent.wav"),
           "agent_video_path": str(dst / "agent.mp4"), "model": a.model_name, "started_at": started, "drift_ms": 0.0,
           "events_path": str(dst / "events.jsonl"), "errors": errors,
           "meta": {"manifest": a.manifest, "clip_s": clip_s, "tail_s": tail_s,
                    "path": "live: Moshi on a Modal GPU, dualplex bot (Pipecat), WebRTC, pipecat-kinesics page in Chrome; "
                            "recorded on the page (avatar canvas and the bot's audio track as received)",
                    "system_prompt_used": False, "variant": a.variant, "vrm": a.vrm, "server_session": server,
                    "av_chain": {"recorder": "mediarecorder-canvas+remote-audio", "converter": "passthrough"}, "live": timing}}
    (dst / "run.json").write_text(json.dumps(run, indent=1))
    return run


async def main() -> None:
    from playwright.async_api import async_playwright

    from ovfdb.schema import read_manifest, run_dir_names, write_manifest

    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--manifest", default="runs_nv/vrm_avatar_moshi_bidcancel_max04_eyes_tokens/manifest.jsonl",
                    help="the 121 generation rows of the NVIDIA test split")
    ap.add_argument("--bot-url", default="")
    ap.add_argument("--bot-url-file", default="", help="written by `modal run modal_tokens.py::serve --url-file`; <file>.ready appears when the model is loaded")
    ap.add_argument("--sessions-dir", default="", help="where the bot's session records arrive (serve --sessions-dir)")
    ap.add_argument("--kinesics", default=os.environ.get("KINESICS", ""))
    ap.add_argument("--model-name", required=True)
    ap.add_argument("--variant", default="tokens", help="a label for run.json: tokens, base, tokens-hidden")
    ap.add_argument("--provider", default="moshi_live+vrm")
    ap.add_argument("--vrm", default="avatar")
    ap.add_argument("--port", type=int, default=5181)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--tail-s", type=float, default=5.0)
    ap.add_argument("--warmup", type=int, default=1, help="sessions before the first recorded clip, so the page has a measured sound lag")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--wait-bot-s", type=float, default=1500.0)
    a = ap.parse_args()
    kinesics = Path(a.kinesics).resolve()
    assert (kinesics / "web").is_dir(), "--kinesics must point at pipecat-kinesics"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    samples = list(read_manifest(a.manifest))
    names = run_dir_names(samples)
    rows = [(names[(s.clip_id, s.bucket.value)], s) for s in samples]
    write_manifest(samples, out / "manifest.jsonl")
    todo = [(k, s) for k, s in rows if not (out / k / "run.json").exists()][a.offset:]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(rows)} clips, {len(todo)} to record", flush=True)
    if not todo:
        return

    bot_url = a.bot_url
    if a.bot_url_file:
        f, end = Path(a.bot_url_file), time.time() + a.wait_bot_s
        while not Path(str(f) + ".ready").exists():
            if time.time() > end:
                raise SystemExit("the bot did not become ready")
            time.sleep(2)
        bot_url = f.read_text().strip()
    assert bot_url, "--bot-url or --bot-url-file"
    print(f"bot: {bot_url}", flush=True)
    vite = start_vite(kinesics, bot_url, a.port, out / "vite.log")
    sessions = Path(a.sessions_dir) if a.sessions_dir else None
    git = lambda *c: subprocess.run(["git", "-C", str(kinesics), *c], capture_output=True, text=True).stdout.strip()  # noqa: E731
    meta = {"started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "bot_url_host": "modal tunnel" if "modal" in bot_url else bot_url,
            "model": a.model_name, "variant": a.variant, "vrm": a.vrm, "tail_s": a.tail_s, "headless": a.headless,
            "kinesics_commit": git("rev-parse", "HEAD"), "kinesics_uncommitted": git("status", "--short").splitlines(), "clips": []}
    failed = 0
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(channel="chrome", headless=a.headless, args=[
                "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
                "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", f"--window-size={VIEW_W + PANEL_W},{VIEW_H + 90}"])
            ctx = await browser.new_context(viewport={"width": VIEW_W + PANEL_W, "height": VIEW_H}, device_scale_factor=1)
            await ctx.add_init_script(INIT_JS)
            base = f"http://localhost:{a.port}"
            for i in range(a.warmup):
                k, s = todo[0]
                try:
                    r = await record_clip(ctx, base, s, out / "_warmup" / f"{i}", a, sessions)
                    print(f"warm-up {i}: {r['meta']['live']['page_pictures_per_second']}, lag {r['meta']['live']['cue_lag_ms_stored']} ms", flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"warm-up {i} failed: {type(e).__name__}: {e}", flush=True)
            for n, (k, s) in enumerate(todo):
                for attempt in (1, 2):
                    t0 = time.time()
                    try:
                        if (out / k).exists():
                            shutil.rmtree(out / k)
                        r = await record_clip(ctx, base, s, out / k, a, sessions)
                        lv = r["meta"]["live"]
                        print(f"[{n + 1}/{len(todo)}] {k}: {lv['video_frames']} pictures ({lv['video_fps']} per second), page "
                              f"{lv['page_pictures_per_second']['median']:.0f} per second, {lv['cue_messages']} cue messages, ready after "
                              f"{lv['connect_to_bot_ready_s']} s, server {r['meta']['server_session']}, {time.time() - t0:.0f} s"
                              + (f"  MARKED: {r['errors']}" if r["errors"] else ""), flush=True)
                        meta["clips"].append({"key": k, "errors": r["errors"], "attempt": attempt})
                        break
                    except Exception as e:  # noqa: BLE001
                        print(f"[{n + 1}/{len(todo)}] {k}: attempt {attempt} FAILED {type(e).__name__}: {str(e)[:300]}", flush=True)
                        if (out / k / "run.json").exists():
                            (out / k / "run.json").unlink()
                        if attempt == 2:
                            failed += 1
                            meta["clips"].append({"key": k, "failed": f"{type(e).__name__}: {str(e)[:300]}"})
                        await asyncio.sleep(5)
            await browser.close()
    finally:
        os.killpg(os.getpgid(vite.pid), signal.SIGTERM)
        meta["ended"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        prev = json.loads((out / "live_meta.json").read_text()) if (out / "live_meta.json").exists() else []
        (out / "live_meta.json").write_text(json.dumps((prev if isinstance(prev, list) else [prev]) + [meta], indent=1))
    print(f"done, {failed} failed", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
