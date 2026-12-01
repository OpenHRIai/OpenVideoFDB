"""Record through the probe page `scripts/av_offset_page.html` (steps 2 and 3 of `results/av_offset_source.md`).

    # local loopback control, free: flash + click source, two peer connections on localhost, headless Chrome
    uv run python scripts/av_offset_probe.py loopback --name base --repeats 5 --seconds 40
    uv run python scripts/av_offset_probe.py loopback --name vdelay300 --vdelay 300 --repeats 3
    uv run python scripts/av_offset_probe.py loopback --name jitter --vjitter 300 --sync 0

    # real vendor sessions (PAID): same page, same streamer, recorded both ways at once, WebM kept
    uv run python scripts/av_offset_probe.py vendor --vendor tavus --rows <row> <row> ...

The recording chain is the production one: `ProbeAvatar` subclasses `PlaywrightAvatar` (same Chrome launch, same
WebSocket protocol, same `_webm_to_mp4`), runs under `ovfdb.harness.streamer.stream_sample`, and only swaps the
page for the probe copy, keeps every WebM and stores the page's probe records. Outputs per run directory
`runs/av_offset/<group>/<name>/`: `agent.wav` (AudioWorklet path), `agent.webm` / `agent.mp4` (MediaRecorder on the raw
remote tracks, the production recording), `agent_played.webm` / `.mp4` (MediaRecorder on a canvas copy of each frame the <video>
element presents, with the raw audio track), `agent_source.webm` / `.mp4` (loopback only: MediaRecorder on the source, no WebRTC), `probe.json`
(per-frame presentation records, getStats samples, SDP stream ids), `events.jsonl`, `run.json`.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import dataclasses
import functools
import http.server
import json
import logging
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote

import numpy as np
import websockets

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from ovfdb.harness import streamer  # noqa: E402
from ovfdb.harness.base import AudioOut  # noqa: E402
from ovfdb.harness.providers import playwright_avatar as pa  # noqa: E402
from ovfdb.schema import read_manifest  # noqa: E402

log = logging.getLogger("av_offset_probe")
PAGE = REPO / "scripts/av_offset_page.html"
OUT = REPO / "runs/av_offset"


class ProbeAvatar(pa.PlaywrightAvatar):
    def __init__(self, vendor: str, sample, loop_params: dict | None = None) -> None:
        self.loop_params = loop_params or {}
        self._extra: dict[int, bytes] = {}
        self._probe: dict = {}
        if vendor == "loopback":
            # no vendor session: fill the fields PlaywrightAvatar.__init__ would set
            self.vendor, self.name, self.sample, self.headless = "loopback", "loopback", sample, True
            self.out = asyncio.Queue(); self.errors = []; self.quota_hit = ""; self.meta = {}
            self.out_dir = None; self.agent_video_path = None; self.trust_stamp_s = 60.0
            self._started = False; self._ws = None; self._ws_server = None; self._http = None; self._tmp = None
            self._pw = None; self._browser = None; self._page = None
            self._ready = asyncio.Event(); self._stopped = asyncio.Event()
            self._webm = None; self._page_stats = {}; self._session = None; self.model = "loopback"
        else:
            super().__init__(vendor, sample)

    def _serve_http(self) -> int:
        self._tmp = Path(tempfile.mkdtemp(prefix="ovfdb_probe_"))
        shutil.copy(PAGE, self._tmp / "avatar.html")                      # the probe copy under the production name
        if self.vendor != "loopback":
            os.symlink(Path(self.sample.user_video_path).resolve(), self._tmp / "user.mp4")
            os.symlink(Path(self.sample.user_audio_path).resolve(), self._tmp / "user.wav")
        port = pa._free_port()
        handler = functools.partial(pa._Quiet, directory=str(self._tmp))
        self._http = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=self._http.serve_forever, daemon=True).start()
        return port

    async def _ws_handler(self, ws) -> None:        # production handler + messages 0x03, 0x04 and "probe"
        self._ws = ws
        try:
            async for msg in ws:
                if isinstance(msg, bytes):
                    if msg[0] == 1:
                        t = struct.unpack_from("<d", msg, 1)[0]
                        await self.out.put(AudioOut(pcm16k=bytes(msg[9:]), t_received=max(0.0, t)))
                    elif msg[0] == 2:
                        self._webm = bytes(msg[1:])
                    elif msg[0] in (3, 4):
                        self._extra[msg[0]] = bytes(msg[1:])
                    continue
                o = json.loads(msg)
                ev = o.get("ev")
                if ev == "log":
                    log.info("%s page: %s", self.name, o.get("msg"))
                elif ev == "ready":
                    self._page_stats["remote_video"] = o.get("video"); self._ready.set()
                elif ev == "error":
                    self.errors.append(f"page: {o.get('msg')}"); self._ready.set()
                elif ev == "started":
                    self._page_stats["rec_start_s"] = o.get("rec_start_s")
                elif ev == "vendor_stopped":
                    self.errors.append(f"vendor ended session: {o.get('reason')}")
                elif ev in ("first_audio", "first_video"):
                    self._page_stats[f"{ev}_s"] = o.get("t")
                elif ev == "probe":
                    self._probe = o.get("probe") or {}
                elif ev == "stopped":
                    self._page_stats.update(o.get("stats") or {}); self._stopped.set()
        except websockets.ConnectionClosed:
            pass

    async def _start_once(self, system_prompt: str, max_s: float, agent_speaks_first: bool) -> None:
        if self.vendor != "loopback":
            return await super()._start_once(system_prompt, max_s, agent_speaks_first)
        from playwright.async_api import async_playwright
        http_port = self._serve_http()
        ws_port = pa._free_port()
        self._ws_server = await websockets.serve(self._ws_handler, "127.0.0.1", ws_port, max_size=None)
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(                      # identical to production
            channel="chrome", headless=self.headless,
            args=["--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream",
                  "--disable-features=WebRtcHideLocalIpsWithMdns"])
        ctx = await self._browser.new_context(viewport={"width": 1280, "height": 720})
        self._page = await ctx.new_page()
        self._page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        p = "&".join(f"{k}={quote(str(v))}" for k, v in self.loop_params.items())
        await self._page.goto(f"http://127.0.0.1:{http_port}/avatar.html?vendor=loopback&ws={ws_port}&{p}")
        await asyncio.wait_for(self._ready.wait(), timeout=pa.READY_TIMEOUT_S)
        if self.errors:
            raise RuntimeError(self.errors[-1])
        self.meta.update({"vendor": "loopback", **self.loop_params})

    async def stop(self) -> None:                   # production stop, but every WebM is kept and converted
        try:
            if self._ws is not None and self._started:
                await self._ws.send(json.dumps({"cmd": "stop"}))
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stopped.wait(), timeout=pa.STOP_TIMEOUT_S)
                if not self._stopped.is_set():
                    self.errors.append("page did not confirm stop")
            self.meta.update({k: (round(v, 3) if isinstance(v, float) else v) for k, v in self._page_stats.items()})
            if self.out_dir is not None:
                self.out_dir.mkdir(parents=True, exist_ok=True)
                (self.out_dir / "probe.json").write_text(json.dumps(self._probe))
                for stem, blob in (("agent", self._webm), ("agent_played", self._extra.get(3)), ("agent_source", self._extra.get(4))):
                    if not blob:
                        continue
                    webm = self.out_dir / f"{stem}.webm"
                    webm.write_bytes(blob)
                    ok = await asyncio.to_thread(pa._webm_to_mp4, webm, self.out_dir / f"{stem}.mp4")
                    if not ok:
                        self.errors.append(f"ffmpeg failed on {stem}.webm")
                if self._webm:
                    self.agent_video_path = str(self.out_dir / "agent.mp4")
        finally:
            await self._teardown()

    async def _teardown(self, keep_session: bool = False) -> None:
        if self._session is None:
            keep_session = True
        await super()._teardown(keep_session=keep_session)


def _silent_wav(seconds: float) -> Path:
    import soundfile as sf
    p = OUT / "loopback" / f"_silence_{int(seconds)}s.wav"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        sf.write(str(p), np.zeros(int(seconds * 16000), np.int16), 16000, subtype="PCM_16")
    return p


async def run_one(agent: ProbeAvatar, sample, mode: str, out_dir: Path, tail_s: float) -> dict:
    run = await streamer.stream_sample(sample, agent, mode, tail_s=tail_s, out_dir=out_dir)
    return {"out": str(out_dir), "errors": run.errors}


def cmd_loopback(a) -> None:
    template = read_manifest(REPO / "manifest/nvidia_test.jsonl")[0]
    sample = dataclasses.replace(template, clip_id="loopback", user_audio_path=str(_silent_wav(a.seconds)),
                                 user_video_path="", system_prompt="", partner_video_path=None) \
        if dataclasses.is_dataclass(template) else template.model_copy(update={
            "clip_id": "loopback", "user_audio_path": str(_silent_wav(a.seconds)), "user_video_path": "", "system_prompt": ""})
    params = {"vdelay": a.vdelay, "vjitter": a.vjitter, "adelay": a.adelay, "sync": a.sync}
    for i in range(a.repeats):
        out = OUT / "loopback" / a.name / f"r{i:02d}"
        if (out / "run.json").exists():
            continue
        t = time.time()
        r = asyncio.run(run_one(ProbeAvatar("loopback", sample, params), sample, "a2a", out, tail_s=1.0))
        print(a.name, i, r, f"{time.time() - t:.0f}s", flush=True)


def cmd_vendor(a) -> None:
    samples = read_manifest(REPO / "manifest/nvidia_test.jsonl")
    names = streamer.run_dir_names(samples)
    by_dir = {names[(s.clip_id, s.bucket.value)]: s for s in samples}
    mode = "av" if a.vendor == "tavus" else "a2a"
    for row in a.rows:
        s = by_dir[row]
        out = OUT / "vendor" / a.vendor / (row + a.tag)
        if (out / "run.json").exists():
            continue
        t = time.time()
        r = asyncio.run(run_one(ProbeAvatar(a.vendor, s), s, mode, out, tail_s=streamer.DEFAULT_TAIL_S))
        print(a.vendor, row, r, f"{time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("loopback")
    lp.add_argument("--name", required=True); lp.add_argument("--repeats", type=int, default=3)
    lp.add_argument("--seconds", type=float, default=40.0)
    lp.add_argument("--vdelay", type=float, default=0.0); lp.add_argument("--vjitter", type=float, default=0.0)
    lp.add_argument("--adelay", type=float, default=0.0); lp.add_argument("--sync", type=int, default=1)
    vp = sub.add_parser("vendor")
    vp.add_argument("--vendor", required=True, choices=["tavus", "anam", "heygen"]); vp.add_argument("--rows", nargs="+", required=True)
    vp.add_argument("--tag", default="", help="suffix of the output directory, for a repeat of the same row")
    a = ap.parse_args()
    {"loopback": cmd_loopback, "vendor": cmd_vendor}[a.cmd](a)
