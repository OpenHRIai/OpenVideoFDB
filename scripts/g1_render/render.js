// Offline, frame-stepped rendering of the simulated Unitree G1 of the pipecat-kinesics web client.
//
// The page uses the client's own modules unchanged (alias @kin = pipecat-kinesics web/src): the cue tracker, the
// kinesics realizer with its measured profiles, the G1 adapter with its mapping table, the robot loop (limiter and
// the MuJoCo stand-in controller, 50 control ticks per second) and the robot view.  Only the clock differs: instead
// of the display's frames in real time, `renderClip` walks a clip at 60 steps per second of clip time and hands
// every second picture (30 per second) to the caller.
//
// Clock relation, as in scripts/vrm_render: a cue message arrives at the moment the bot sent it (`now_ms`) and the
// sound is heard at the time the message gives, with no lag.

import loadMujoco from '@mujoco/mujoco';
import { loadG1 } from '@kin/robot/g1-model.js';
import { RobotLoop } from '@kin/robot/robot-loop.js';
import { RobotView } from '@kin/robot/robot-view.js';
import { CueTracker } from '@kin/turn-cues.js';
import { G1Kinesics } from '@kin/kinesics/g1-adapter.js';
import { pickMapping } from '@kin/kinesics/mapping.js';
import PROFILES from '@kin/kinesics/profiles.json';
import MAPPINGS from '@kin/kinesics/mappings.json';

const params = new URLSearchParams(location.search);
const view = new RobotView(document.getElementById('view'));
const mapping = pickMapping(MAPPINGS, 'g1', params.get('g1map'));
const DEG = 180 / Math.PI, SIM_HZ = 60;
// ?direct=1 draws the joint targets as they are: no limiter, no servos, no physics.  Against the default (the page's
// simulation), it shows what the robot's dynamics cost a cue.
const DIRECT = params.get('direct') === '1';
let mujoco = null, model = null, robot = null;

window.__ready = (async () => {
  mujoco = await loadMujoco();
  ({ model } = await loadG1(mujoco, async (rel) => {
    const res = await fetch(`/g1/${rel}`);
    if (!res.ok || (res.headers.get('content-type') || '').includes('text/html')) throw new Error(`cannot load /g1/${rel}`);
    return new Uint8Array(await res.arrayBuffer());
  }, () => {}));
  const built = view.build(mujoco, model);
  robot = new RobotLoop(mujoco, model, { holdPelvis: true });   // the stand-in controller does not balance: the pelvis is held
  view.update(robot.sim.d);
  view.resize();
  const cam = view.camera;
  return { mapping: mapping.name, direct: DIRECT, targets: mapping.targets, parts: built.parts, width: view.renderer.domElement.width, height: view.renderer.domElement.height,
    camera: { position: cam.position.toArray(), target: view.controls.target.toArray(), fov_deg: cam.fov }, mujoco: mujoco.mj_versionString() };
})();

/** One G1 adapter per clip (its realizer is seeded per clip), reporting the joint angles the body reached. */
function newBody(spec) {
  const g1 = new G1Kinesics(mujoco, model, robot.retargeter.ix, robot.standJoints, PROFILES, mapping, { setting: spec.setting || 'video_call', seed: spec.seed });
  const reached = { a: null };
  g1.observe = (actual) => { reached.a = actual; };
  return { g1, reached, ix: g1.targets };
}

/**
 * spec.cues     the bot-turn-cue messages of the clip, each with now_ms, in order
 * spec.frames   number of pictures to make, at 30 per second
 * spec.seed     for the realizer's glances and blinks
 * spec.setting  profile name ('video_call')
 * @returns the movements the realizer started, and per picture the angles the mapped joints reached (degrees from rest)
 */
window.renderClip = async (spec) => {
  const tracker = new CueTracker({ lagMs: 0, learnLag: false });
  robot.reset(); robot.resetClock();
  const { g1, reached, ix } = newBody(spec);
  robot.cues = g1;
  const canvas = view.renderer.domElement, cues = spec.cues, sub = SIM_HZ / 30;
  let next = 0, batch = [];
  const shown = [];
  for (let k = 0; k < spec.frames; k++) {
    for (let j = k === 0 ? sub - 1 : 0; j < sub; j++) {
      const step = k * sub - (sub - 1 - j), t = step * 1000 / SIM_HZ;
      while (next < cues.length && cues[next].now_ms <= t) {
        const m = cues[next++];
        if (tracker.observe(m, m.now_ms)) g1.plan(tracker, t, 0);
      }
      if (DIRECT) {
        if (j === sub - 1) {
          const q = g1.target(t), sim = robot.sim, qpos = sim.d.qpos;
          for (let i = 0; i < sim.n; i++) qpos[sim.qadr[i]] = q[i];
          mujoco.mj_forward(model, sim.d);
          reached.a = Float64Array.from(q);
        }
      } else robot.advance(t, NaN);
    }
    view.update(robot.sim.d);
    view.render();
    batch.push(canvas.toDataURL('image/jpeg', 0.92));
    shown.push(ix.map(([, i]) => (reached.a ? Math.round((reached.a[i] - g1.rest[i]) * DEG * 100) / 100 : 0)));
    if (batch.length >= (spec.batch || 30)) { await window.pushFrames(batch); batch = []; }
  }
  if (batch.length) await window.pushFrames(batch);
  return { moves: g1.take(), shown, joints: ix.map(([n]) => n) };
};

/**
 * The known-pose check: holds given joint angles (degrees from rest, by joint name of the mapping) for `settle`
 * control ticks each and draws one picture per pose.  Returns the angles reached.
 */
window.renderPoses = async (poses, settle = 150) => {
  robot.reset(); robot.resetClock();
  const { g1, reached, ix } = newBody({ seed: 1 });
  const q = new Float64Array(g1.rest.length);
  let want = {};
  robot.cues = { reset() {}, plan() {}, take() { return []; }, observe: g1.observe,
    target() { q.set(g1.rest); for (const [n, i] of ix) q[i] += (want[n] || 0) / DEG; return q; } };
  const canvas = view.renderer.domElement, out = [];
  let t = 0, batch = [];
  robot.advance(t, NaN);
  for (const p of poses) {
    want = p;
    for (let k = 0; k < settle; k++) { t += 20; robot.advance(t, NaN); }
    view.update(robot.sim.d);
    view.render();
    batch.push(canvas.toDataURL('image/jpeg', 0.92));
    out.push(Object.fromEntries(ix.map(([n, i]) => [n, Math.round((reached.a[i] - g1.rest[i]) * DEG * 1000) / 1000])));
    if (batch.length >= 30) { await window.pushFrames(batch); batch = []; }
  }
  if (batch.length) await window.pushFrames(batch);
  return out;
};
