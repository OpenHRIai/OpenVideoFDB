"""Free end-to-end self-test of the avatar recorder (no vendor session, no cost).

    uv run python scripts/avatar_recorder_selftest.py                 # no added delay
    uv run python scripts/avatar_recorder_selftest.py --vdelay 300    # video held back 300 ms before sending

Runs the PRODUCTION chain unmodified: `PlaywrightAvatar("heygen", ...)` under `streamer.stream_sample`, the
production page `ovfdb/harness/web/avatar.html` with `av_probe.js`, the production WebSocket protocol and
`_webm_to_mp4`, in the same headless Chrome. Only two things are replaced: the vendor's REST session (a dummy
that returns a made-up room) and the LiveKit JavaScript SDK, whose download is intercepted and answered with a
stub. The stub's "room" is a local loopback: a canvas that turns white for 100 ms at each whole second and a
30 ms tone burst at each whole second, sent from one peer connection to another on localhost, delivered to the
page as participant "heygen".

Checks, printed and written to `runs/av_offset/selftest/<name>/selftest.json`:
  - the run completes without errors and `agent.webm` is kept beside `agent.mp4`;
  - `agent.mp4` holds the WebM's frame times (conversion shift 0 ms);
  - flash minus click, ms, in `agent.webm` and `agent.mp4` (the loopback's known behaviour: about -105 ms raw,
    unchanged by `--vdelay`, because Chrome has sender capture times on a loopback);
  - run meta carries `av_chain` and `av_timing`, and `ovfdb.score.av_timing.flags` reports capture-time stamping
    with a video delay of about 25 ms (about 325 ms with `--vdelay 300`).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
OUT = REPO / "runs/av_offset/selftest"

STUB = r"""
(function () {
  const VDELAY = __VDELAY__;
  class Room {
    constructor() { this.h = {}; this.localParticipant = {publishTrack: async () => ({}), publishData: async () => {}}; }
    on(ev, cb) { (this.h[ev] = this.h[ev] || []).push(cb); return this; }
    emit(ev, ...a) { (this.h[ev] || []).forEach(cb => cb(...a)); }
    async connect() {
      const sctx = new AudioContext({sampleRate: 48000}); await sctx.resume();
      const secs = 200, buf = sctx.createBuffer(1, secs * 48000, 48000), d = buf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = (Math.random() - 0.5) * 0.002;
      for (let k = 1; k < secs; k++) for (let i = 0; i < 1440; i++) d[k * 48000 + i] = 0.8 * Math.sin(2 * Math.PI * 1000 * i / 48000);
      const sdest = sctx.createMediaStreamDestination(), src = sctx.createBufferSource(); src.buffer = buf; src.connect(sdest);
      const cv = document.createElement("canvas"); cv.width = 640; cv.height = 360; const g = cv.getContext("2d");
      const T0 = sctx.currentTime + 0.3; src.start(T0); let n = 0;
      setInterval(() => { const a = sctx.currentTime - T0; const on = a > 0.5 && (a - Math.floor(a)) < 0.1;
        g.fillStyle = on ? "#fff" : "#202020"; g.fillRect(0, 0, 640, 360); g.fillStyle = "#0a0"; g.fillRect((n++ * 7) % 640, 340, 20, 20); }, 8);
      const vTrack = cv.captureStream(30).getVideoTracks()[0], aTrack = sdest.stream.getAudioTracks()[0];
      const pc1 = new RTCPeerConnection({encodedInsertableStreams: true}), pc2 = new RTCPeerConnection();
      this.pcs = [pc1, pc2];
      pc1.onicecandidate = e => e.candidate && pc2.addIceCandidate(e.candidate);
      pc2.onicecandidate = e => e.candidate && pc1.addIceCandidate(e.candidate);
      pc2.ontrack = (e) => this.emit("trackSubscribed", {kind: e.track.kind, mediaStreamTrack: e.track}, null, {identity: "heygen"});
      const s = new MediaStream();
      const hold = (sender, base) => { const {readable, writable} = sender.createEncodedStreams(); let last = 0;
        readable.pipeThrough(new TransformStream({transform(fr, ctl) { const now = performance.now(); const due = Math.max(now + base, last + 0.05); last = due;
          if (due - now < 0.5) ctl.enqueue(fr); else setTimeout(() => ctl.enqueue(fr), due - now); }})).pipeTo(writable); };
      hold(pc1.addTrack(aTrack, s), 0); hold(pc1.addTrack(vTrack, s), VDELAY);
      const offer = await pc1.createOffer(); await pc1.setLocalDescription(offer); await pc2.setRemoteDescription(offer);
      const ans = await pc2.createAnswer(); await pc2.setLocalDescription(ans); await pc1.setRemoteDescription(ans);
      await new Promise(res => setTimeout(res, 3000));
    }
    async disconnect() { (this.pcs || []).forEach(p => p.close()); }
  }
  window.LivekitClient = {Room, RoomEvent: {TrackSubscribed: "trackSubscribed", DataReceived: "dataReceived", Disconnected: "disconnected"},
                          Track: {Source: {Microphone: "microphone"}}};
})();
"""


class _DummySession:
    session_id = "selftest"

    async def create(self, system_prompt: str, max_s: float, agent_speaks_first: bool) -> str:
        return "wss://selftest.invalid|selftest-token"

    async def end(self) -> None:
        return None


async def run(name: str, vdelay: float, seconds: float) -> Path:
    import dataclasses

    import soundfile as sf
    from playwright.async_api import BrowserContext

    from ovfdb.harness import streamer
    from ovfdb.harness.providers.playwright_avatar import PlaywrightAvatar
    from ovfdb.schema import read_manifest

    os.environ.setdefault("HEYGEN_API_KEY", "selftest")          # never used: the session is the dummy above
    sample = read_manifest(REPO / "manifest/nvidia_test.jsonl")[0]
    OUT.mkdir(parents=True, exist_ok=True)
    wav = OUT / f"_user_{int(seconds)}s.wav"                      # the clip's first seconds as the user's audio (local only)
    x, sr = sf.read(sample.user_audio_path, dtype="int16")
    sf.write(str(wav), x[: int(seconds * sr)], sr, subtype="PCM_16")
    sample = dataclasses.replace(sample, clip_id="selftest", user_audio_path=str(wav))
    stub = STUB.replace("__VDELAY__", str(float(vdelay)))
    orig = BrowserContext.new_page

    async def new_page(self):                                    # answer the SDK download with the stub
        page = await orig(self)
        await page.route("**/livekit-client*", lambda route: route.fulfill(status=200, content_type="application/javascript", body=stub))
        return page

    BrowserContext.new_page = new_page
    try:
        agent = PlaywrightAvatar("heygen", sample)
        agent._session = _DummySession()
        out = OUT / name
        r = await streamer.stream_sample(sample, agent, "a2a", tail_s=1.0, out_dir=out)
    finally:
        BrowserContext.new_page = orig
    if r.errors:
        print("errors:", r.errors)
    return out


def check(out: Path, vdelay: float) -> dict:
    import av_offset_flash as F
    import av_offset_followup as U

    from ovfdb.score import av_timing as A
    run_json = json.loads((out / "run.json").read_text())
    meta = run_json["meta"]
    res: dict = {"errors": run_json["errors"], "webm_kept": (out / "agent.webm").exists(), "mp4": (out / "agent.mp4").exists(),
                 "av_chain": meta.get("av_chain"), "av_timing": meta.get("av_timing")}
    a, b = U.frame_times(out / "agent.webm"), U.frame_times(out / "agent.mp4")
    d = np.array([a[np.argmin(np.abs(a - x))] - x for x in b]) * 1000
    res.update(frames_webm=len(a), frames_mp4=len(b), conversion_shift_ms_max_abs=float(np.abs(d).max()))
    for ext in ("webm", "mp4"):
        fl, _ = F.flashes(out / f"agent.{ext}")
        lags = F.pair(fl, F.clicks(F.audio_by_pts(out / f"agent.{ext}")))
        res[f"flash_minus_click_ms_{ext}"] = {"n": len(lags), "median": float(np.median(lags)) if lags else None}
    res["flags"] = A.flags(meta.get("av_timing"))
    t = meta.get("av_timing") or {}
    want_delay = 25.0 + vdelay
    res["pass"] = bool(not res["errors"] and res["webm_kept"] and res["mp4"] and res["conversion_shift_ms_max_abs"] <= 1.5
                       and (meta.get("av_chain") or {}).get("converter") == "passthrough"
                       and A.converter_of(meta) == "passthrough"
                       and t.get("n_frames", 0) > 100 and (t.get("capture_time_share") or 0) >= 0.9
                       and abs((t.get("video_delay_ms") or 1e9) - want_delay) < 40
                       and t.get("same_sync_group") is True
                       and any("capture-time stamping" in f for f in res["flags"])
                       and res["flash_minus_click_ms_mp4"]["n"] >= 5
                       and abs(res["flash_minus_click_ms_mp4"]["median"] - res["flash_minus_click_ms_webm"]["median"]) <= 5)
    (out / "selftest.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vdelay", type=float, default=0.0, help="ms the video is held back before sending")
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    out = asyncio.run(run(a.name or f"vdelay{int(a.vdelay)}", a.vdelay, a.seconds))
    res = check(out, a.vdelay)
    print(json.dumps(res, indent=1))
    sys.exit(0 if res["pass"] else 1)
