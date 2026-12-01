"""Record the simulated Unitree G1 of pipecat-kinesics on the live path, one session per clip, for the cue judge.

The G1 counterpart of `scripts/vrm_live_record.py`, and the same driver: this file changes only what differs for
the robot and calls that script's `main`. The same bot (Moshi with action tokens on a GPU, Pipecat), the same
WebRTC connection, the same page in Chrome, the same recorded users in place of the microphone. The differences:

1. The page is opened with `?body=robot&g1map=<mapping>&timeline=0`, so the robot pane takes the place of the
   avatar's (640 by 480 pixels), and the driver waits until the page has loaded MuJoCo and the G1 model.
2. The recording is taken from the robot pane's canvas.
3. Per clip, `reached.jsonl` holds the angles the mapped joints reached in the page's simulation, once per picture
   the page drew, on the clip's clock. They are **not** an input to any score (scores read the video only); they
   are kept to check a body reader against on the recorded video.

    KINESICS=/path/to/pipecat-kinesics uv run python scripts/g1_live_record.py runs_nv/g1_live_moshi_bidcancel \
        --bot-url-file <file> --sessions-dir <dir> --model-name lead8-drop0-human-cancel --g1map turn_bend

All other options are those of `vrm_live_record.py`.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vrm_live_record as V  # noqa: E402

G1MAP = "turn_bend"
if "--g1map" in sys.argv:
    i = sys.argv.index("--g1map")
    G1MAP = sys.argv[i + 1]
    del sys.argv[i:i + 2]
if "--provider" not in sys.argv:
    sys.argv += ["--provider", "moshi_live+g1"]

AVATAR_CANVAS = "window.__kinesics.avatar.renderer.domElement"
assert AVATAR_CANVAS in V.INIT_JS
V.INIT_JS = V.INIT_JS.replace(AVATAR_CANVAS, "document.querySelector('#robot-view canvas')") + r"""
(() => {
  // the angles the mapped joints reached in the simulation, once per picture the page drew, on the clip's clock
  const R = window.__live, start = R.start, stop = R.stop, DEG = 180 / Math.PI;
  let rows = [], on = false;
  const flush = () => { if (rows.length) { const r = rows; rows = []; return window.__pushReached(JSON.stringify(r)); } };
  const tick = (t) => {
    if (!on) return;
    const g = window.__kinesics.g1, sim = window.__robot.sim;
    rows.push([Math.round((performance.now() - R.clipStart) * 10) / 10,
               ...g.targets.map(([, i]) => Math.round((sim.d.qpos[sim.qadr[i]] - g.rest[i]) * DEG * 100) / 100)]);
    if (rows.length >= 120) flush();
    requestAnimationFrame(tick);
  };
  R.start = () => {
    const info = start();
    window.__pushReached(JSON.stringify({ columns: ['clip_ms', ...window.__kinesics.g1.targets.map(([n]) => n)] }));
    on = true; requestAnimationFrame(tick);
    return { ...info, g1_mapping: window.__kinesics.g1.mapping?.name ?? null, robot_driven_by_cues: window.__robot.cues === window.__kinesics.g1 };
  };
  R.stop = async () => { on = false; await flush(); return stop(); };
})();
"""

_record_clip = V.record_clip


class _Ctx:
    """The browser context, with pages that open the robot's view and report the reached angles."""

    def __init__(self, ctx, dst: Path):
        self._ctx, self._dst = ctx, dst

    async def new_page(self):
        page = await self._ctx.new_page()
        goto, dst = page.goto, self._dst

        async def push(text: str) -> None:
            data = json.loads(text)
            with (dst / "reached.jsonl").open("a") as f:
                for row in (data if isinstance(data, list) else [data]):
                    f.write(json.dumps(row) + "\n")

        async def goto_robot(url: str, **kw):
            assert "body=avatar" in url
            await page.expose_function("__pushReached", push)
            r = await goto(url.replace("body=avatar", f"body=robot&g1map={G1MAP}"), **kw)
            await page.wait_for_function("() => window.__robot && window.__kinesics.g1", timeout=180000)
            return r

        page.goto = goto_robot
        return page


async def record_clip(ctx, base, sample, dst, a, sessions):
    run = await _record_clip(_Ctx(ctx, Path(dst)), base, sample, dst, a, sessions)
    run["meta"].pop("vrm", None)
    run["meta"].update(body="unitree_g1", g1map=G1MAP,
                       path=run["meta"]["path"].replace("avatar canvas", "robot canvas") + "; simulated G1 with the pelvis held")
    (Path(dst) / "run.json").write_text(json.dumps(run, indent=1))
    return run


V.record_clip = record_clip

if __name__ == "__main__":
    import asyncio
    asyncio.run(V.main())
