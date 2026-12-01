// Offline, frame-stepped rendering of the VRM avatar of the pipecat-kinesics web client.
//
// The page uses the client's own modules unchanged (alias @kin = pipecat-kinesics web/src): the cue tracker,
// the kinesics realizer with its measured profiles, the VRM adapter with its mapping table, and the avatar
// view.  Only the clock differs: instead of the display's frames in real time, `renderClip` walks a clip at
// 60 steps per second of clip time (the rate of a display, which the client's mouth smoothing assumes) and
// hands every second picture (30 per second) to the caller.
//
// Clock relation: a cue message arrives at the moment the bot sent it (`now_ms`) and the sound is heard at the
// time the message gives, with no lag.  This is the live path with a network delay of zero and a perfectly
// measured sound lag.

import { AvatarView } from '@kin/avatar.js';
import { CueTracker } from '@kin/turn-cues.js';
import { KinesicsRealizer } from '@kin/kinesics/kinesics-realizer.js';
import { VrmKinesics } from '@kin/kinesics/vrm-adapter.js';
import { modelSettings, pickMapping } from '@kin/kinesics/mapping.js';
import PROFILES from '@kin/kinesics/profiles.json';
import MAPPINGS from '@kin/kinesics/mappings.json';

const params = new URLSearchParams(location.search);
const avatar = new AvatarView(document.getElementById('view'));
const mapping = pickMapping(MAPPINGS, 'vrm', params.get('vrmmap'));
// ?mouthgain= replaces the mapping table's gain from the realizer's resting mouth posture to the model's open-mouth
// expression, and ?mouthmax= its upper limit (`none` removes it); the client's table has 1.6 and 0.4.  The lip
// movement from the audio's loudness is not changed.
if (params.has('mouthgain')) mapping.targets = { ...mapping.targets, mouth: { ...mapping.targets.mouth, mouth: parseFloat(params.get('mouthgain')) } };
if (params.has('mouthmax')) {
  const { max, ...line } = mapping.targets.mouth;
  mapping.targets = { ...mapping.targets, mouth: params.get('mouthmax') === 'none' ? line : { ...line, max: parseFloat(params.get('mouthmax')) } };
}
const restingMouth = (m) => Math.min((mapping.targets.mouth?.mouth ?? 0) * m, mapping.targets.mouth?.max ?? Infinity);
let vrmKinesics = null;

const vrmName = params.get('vrm') || 'riki_minami';
window.__ready = avatar.loadVRM(`/${vrmName}.vrm`).then((vrm) => {
  // The model's settings from the client's table (which expressions make up its open mouth); ?mouthset=aa (or
  // aa+oh) replaces them, to reproduce a model's mouth from before it had an entry.
  const settings = params.has('mouthset') ? { mouth_expressions: params.get('mouthset').split(/[+ ]/).filter(Boolean) } : modelSettings(MAPPINGS, 'vrm', vrmName);
  vrmKinesics = new VrmKinesics(vrm, mapping, settings);
  avatar.frameFace();
  // The client's adapter makes the eyeballs turn by the asked angle (since 2026-11-30; before, the model's own range
  // maps scaled it down: in `avatar`, 90 degrees asked gave 10 degrees of eyeball rotation).  ?eyemap=file puts the
  // file's range maps back: the eye drawing before that change.  ?eyemap=direct is accepted and changes nothing.
  if (params.get('eyemap') === 'file' && vrmKinesics.eyeRangeMapsOfFile)
    for (const [k, [, scale]] of Object.entries(vrmKinesics.eyeRangeMapsOfFile)) vrm.lookAt.applier[k].outputScale = scale;
  // ?camx= and ?camz= move the camera from the client's head-and-shoulders view (x = -0.2 m, a little to the
  // avatar's right; z = 0.52 m in front): camx=0 is a frontal view.
  for (const [axis, key] of [['x', 'camx'], ['z', 'camz']]) if (params.has(key)) avatar.camera.position[axis] = parseFloat(params.get(key));
  avatar.controls.update();
  avatar.resize();
  const gl = avatar.renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info');
  const rm = vrm.lookAt?.applier?.rangeMapHorizontalInner, ro = vrm.lookAt?.applier?.rangeMapHorizontalOuter;
  return { status: avatar.status, mapping: mapping.name, mouthLine: mapping.targets.mouth, mouthExpressions: vrmKinesics.mouthExpressions, eyeMap: rm ? { inner: [rm.inputMaxValue, rm.outputScale], outer: [ro.inputMaxValue, ro.outputScale] } : null, gpu: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
    width: avatar.renderer.domElement.width, height: avatar.renderer.domElement.height };
});

const SIM_HZ = 60;

/**
 * spec.cues     the bot-turn-cue messages of the clip, each with now_ms, in order
 * spec.level    the loudness the client would read at each 60 Hz step (RMS of the 10 ms before it, 0 to 1)
 * spec.frames   number of pictures to make, at 30 per second
 * spec.seed     for the realizer's glances and blinks
 * spec.setting  profile name ('video_call')
 * spec.batch    pictures per call of window.pushFrames
 * @returns the movements the realizer started (its report), and the mouth and gaze shown per picture
 */
window.renderClip = async (spec) => {
  const tracker = new CueTracker({ lagMs: 0, learnLag: false });
  const kinesics = new KinesicsRealizer(PROFILES, { setting: spec.setting || 'video_call', headReturnsWithEyes: !!mapping.head_returns_with_eyes, seed: spec.seed });
  const canvas = avatar.renderer.domElement, cues = spec.cues, level = spec.level, sub = SIM_HZ / 30, dt = 1 / SIM_HZ;
  let next = 0, mouthShown = 0, sample = null, batch = [];
  const shown = [];
  for (let k = 0; k < spec.frames; k++) {
    for (let j = k === 0 ? sub - 1 : 0; j < sub; j++) {
      const step = k * sub - (sub - 1 - j), t = step * 1000 / SIM_HZ;
      while (next < cues.length && cues[next].now_ms <= t) {
        const m = cues[next++];
        if (tracker.observe(m, m.now_ms)) kinesics.plan(tracker, t, 0);
      }
      // The lip movement of the live client (main.js): opened by the loudness of the bot's audio.
      const open = Math.min(1, (level[step] || 0) / 0.08);
      mouthShown += (open - mouthShown) * Math.min(1, dt * (open > mouthShown ? 30 : 12));
      sample = kinesics.sample(t);
    }
    avatar.setKinesics(vrmKinesics, sample, mouthShown);
    avatar.render(1 / 30);
    batch.push(canvas.toDataURL('image/jpeg', 0.92));
    shown.push([Math.round(Math.min(1, Math.max(restingMouth(sample.mouth), mouthShown)) * 1000) / 1000, Math.round(sample.gaze.eyes * 1000) / 1000, Math.round(sample.gaze.head * 1000) / 1000, Math.round(sample.blink * 100) / 100]);
    if (batch.length >= (spec.batch || 30)) { await window.pushFrames(batch); batch = []; }
  }
  if (batch.length) await window.pushFrames(batch);
  return { moves: kinesics.take(), shown };
};

/**
 * The tracker check: draws given poses, one per picture, with nothing else moving.
 * poses: [[head yaw (degrees), eye yaw in the head (degrees), blink (0 to 1), mouth (0 to 1)], ...]
 */
const mouthExpr = params.get('mouthexpr') ? params.get('mouthexpr').split(/[+ ]/).filter(Boolean) : null;
window.renderPoses = async (poses) => {
  const canvas = avatar.renderer.domElement;
  let batch = [];
  for (const [h, e, b, m] of poses) {
    const s = { headYawDeg: h, liveYawDeg: 0, eyeYawDeg: e, headPitchDeg: 0, livePitchDeg: 0, torsoLeanDeg: 0, hand: 0, blink: b, mouth: 0 };
    avatar.setKinesics(vrmKinesics, s, m);
    // ?mouthexpr=oh (or aa+oh): the tracker check draws the mouth sweep with other expressions of the model than
    // the client's `aa`, to see which of a model's mouth shapes the tracker reads.
    if (mouthExpr) {
      const em = vrmKinesics.vrm.expressionManager;
      for (const name of vrmKinesics.mouthExpressions) em.setValue(name, 0);
      for (const name of mouthExpr) em.setValue(name, m);
    }
    avatar.render(1 / 30);
    batch.push(canvas.toDataURL('image/jpeg', 0.92));
    if (batch.length >= 30) { await window.pushFrames(batch); batch = []; }
  }
  if (batch.length) await window.pushFrames(batch);
  return poses.length;
};
