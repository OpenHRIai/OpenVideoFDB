// Audio-video timing self-report for avatar recordings (results/av_offset_source.md).
// Loaded by avatar.html before any vendor SDK. Records, for every frame the remote <video> element presents, when
// it was presented, when it arrived and (if Chrome has an estimate) when the sender captured it; at the end reads
// the receive buffers from getStats() and the stream ids of the remote tracks. The summary goes into the run's
// meta as `av_timing` (read by ovfdb/score/av_timing.py). Why it matters: MediaRecorder stamps a remote video
// frame with the sender's capture time when Chrome has one, and then the recording does not follow the display.
(function () {
  const Orig = window.RTCPeerConnection, pcs = [];
  if (Orig) {
    function PC(...a) { const pc = new Orig(...a); pcs.push(pc); return pc; }
    PC.prototype = Orig.prototype; Object.setPrototypeOf(PC, Orig);
    window.RTCPeerConnection = PC; window.webkitRTCPeerConnection = PC;
  }
  const med = (v) => { v = v.filter(x => x !== null && isFinite(x)).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };
  const r1 = (x) => x === null ? null : Math.round(x * 10) / 10;
  let frames = [], t0 = null, tracks = [], start = null, running = false;
  async function buffers() {
    const out = {};
    for (const pc of pcs) {
      if (pc.connectionState === "closed") continue;
      let rep; try { rep = await pc.getStats(); } catch (e) { continue; }
      rep.forEach(r => {
        if (r.type !== "inbound-rtp" || !tracks.includes(r.trackIdentifier)) return;
        out[r.kind] = {delay: r.jitterBufferDelay, n: r.jitterBufferEmittedCount, lost: r.packetsLost, freezes: r.freezeCount, fps: r.framesPerSecond,
                       playout_ts: r.estimatedPlayoutTimestamp};
      });
    }
    return out;
  }
  function streamIds() {
    const ids = {};
    for (const pc of pcs) {
      const d = pc.remoteDescription; if (!d) continue;
      let kind = null;
      for (const ln of d.sdp.split(/\r?\n/)) {
        if (ln.startsWith("m=")) kind = ln.slice(2).split(" ")[0];
        else if (ln.startsWith("a=msid:") && kind) { const [sid, tid] = ln.slice(7).split(" "); if (tracks.includes(tid)) ids[kind] = sid; }
      }
    }
    return ids;
  }
  window.avProbe = {
    start(video, t0ms, remoteTracks) {
      t0 = t0ms; tracks = (remoteTracks || []).filter(Boolean).map(t => t.id); running = true;
      buffers().then(b => { start = b; });
      if (!video.requestVideoFrameCallback) return;
      const cb = (now, m) => {
        if (!running) return;
        frames.push([(m.presentationTime - t0) / 1000, m.receiveTime === undefined ? null : m.presentationTime - m.receiveTime,
                     m.captureTime === undefined ? null : m.presentationTime - m.captureTime, m.width, m.height]);
        video.requestVideoFrameCallback(cb);
      };
      video.requestVideoFrameCallback(cb);
    },
    async finish() {
      running = false;
      const end = await buffers(), ids = streamIds(), s = {n_frames: frames.length};
      const withCap = frames.filter(f => f[2] !== null);
      s.capture_time_share = frames.length ? Math.round(1000 * withCap.length / frames.length) / 1000 : null;
      s.video_delay_ms = r1(med(withCap.map(f => f[2])));                 // presentation minus sender capture, when known
      s.present_minus_receive_ms = r1(med(frames.map(f => f[1])));
      const per10 = (ix) => { const o = []; if (!frames.length) return o; const T = frames[frames.length - 1][0];
        for (let a = 0; a < T; a += 10) o.push(r1(med(frames.filter(f => f[0] >= a && f[0] < a + 10).map(f => f[ix])))); return o; };
      s.present_minus_receive_by_10s_ms = per10(1);
      if (withCap.length) s.video_delay_by_10s_ms = per10(2);
      for (const kind of ["audio", "video"]) {
        const a = start && start[kind], b = end[kind];
        if (b && b.n) { const d = a && b.n > a.n ? (b.delay - a.delay) / (b.n - a.n) : b.delay / b.n; s[kind + "_jitter_buffer_ms"] = r1(1000 * d);
          s[kind + "_jitter_buffer_raw"] = {start: a ? [a.delay, a.n] : null, end: [b.delay, b.n]}; }
        if (b) { s[kind + "_packets_lost"] = b.lost; if (kind === "video") { s.video_freezes = b.freezes; s.video_fps = b.fps; } }
      }
      s.has_playout_timestamps = !!(end.audio && end.audio.playout_ts && end.video && end.video.playout_ts);
      if (s.has_playout_timestamps) s.video_minus_audio_playout_ms_at_stop = end.video.playout_ts - end.audio.playout_ts;
      s.stream_ids = ids;
      s.same_sync_group = ids.audio !== undefined && ids.video !== undefined ? ids.audio === ids.video && ids.audio !== "-" : null;
      const res = []; let last = null;
      for (const f of frames) { const k = f[3] + "x" + f[4]; if (k !== last) { res.push({t_s: r1(f[0]), width: f[3], height: f[4]}); last = k; } }
      s.resolutions = res.slice(0, 20);
      return s;
    },
  };
})();
