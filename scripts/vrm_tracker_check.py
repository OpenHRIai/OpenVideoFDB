"""How well the face tracker reads a VRM avatar: known poses are drawn, tracked, and compared.

The cue judge scores an agent from its video through the face tracker (`ovfdb/score/lanes.py`).  On a drawn
character the tracker may read a movement weakly or not at all, and the judge then cannot see it.  This script
draws four sweeps with nothing else moving (mouth opening 0 to 1; eye turn -12 to +12 degrees with the head
still; head turn -12 to +12 degrees with the eyes still; blinks), runs the tracker on the video, and reports
per channel the correlation with what was drawn and the size of the reading.

    KINESICS=/path/to/pipecat-kinesics uv run python scripts/vrm_tracker_check.py --out runs/vrm_tracker_check \
        --vrm avatar --camx 0

A VRM file scales the asked eye angle down through its range maps (in `avatar`, 90 degrees asked gives 10 degrees
of eyeball rotation).  The client's adapter has removed them since 2026-11-30, so the eye sweep turns the eyeballs
by the angles asked (`--eye-deg 30`: -30 to +30 degrees); `--eye-file-maps` puts the file's maps back.

Writes `<out>/<vrm>__<camera>/calib.mp4`, `poses.json`, the track, and `<out>/tracker_check.json` (all rows).
"""

import argparse
import asyncio
import base64
import json
import os
import sys
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vrm_render import FPS, HERE, Handler  # noqa: E402

EYE_GAIN = 3.2   # the judge's factor: sine of the eye's angle in the head per eye width of iris offset


def sweeps(eye_deg: float = 12.0) -> tuple[list[list[float]], dict[str, slice]]:
    tri = lambda n: np.concatenate([np.linspace(0, 1, n // 2), np.linspace(1, 0, n - n // 2)])
    n, rest = 4 * FPS, FPS
    z = np.zeros
    parts, spans, at = [], {}, 0

    def add(name, h, e, b, m):
        nonlocal at
        k = len(h)
        parts.append(np.stack([h, e, b, m], 1)); spans[name] = slice(at, at + k); at += k
        parts.append(np.zeros((rest, 4))); at += rest

    two = lambda x: np.concatenate([x, x])
    sym = lambda n, a=12.0: np.concatenate([np.linspace(0, a, n // 4), np.linspace(a, -a, n // 2), np.linspace(-a, 0, n - n // 4 - n // 2)])
    add("mouth", z(2 * n), z(2 * n), z(2 * n), two(tri(n)))
    add("eyes", z(2 * n), two(sym(n, eye_deg)), z(2 * n), z(2 * n))
    add("head", two(sym(n)), z(2 * n), z(2 * n), z(2 * n))
    add("blink", z(2 * n), z(2 * n), two(two(tri(n // 2))), z(2 * n))
    return np.concatenate(parts).round(4).tolist(), spans


async def render(a, url: str, poses, dst: Path):
    from playwright.async_api import async_playwright
    ff = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(dst), stdin=asyncio.subprocess.PIPE)

    async def push(frames):
        for f in frames:
            ff.stdin.write(base64.b64decode(f.split(",", 1)[1]))
        await ff.stdin.drain()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = await (await browser.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=1)).new_page()
        await page.expose_function("pushFrames", push)
        await page.goto(url)
        a.page_info = await page.evaluate("() => window.__ready")
        await page.evaluate("p => window.renderPoses(p)", poses)
        await browser.close()
    ff.stdin.close()
    assert await ff.wait() == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/vrm_tracker_check")
    ap.add_argument("--kinesics", default=os.environ.get("KINESICS", ""))
    ap.add_argument("--vrm", nargs="+", default=["riki_minami"]); ap.add_argument("--vrm-dir", default="")
    ap.add_argument("--camx", nargs="+", default=[""]); ap.add_argument("--camz", nargs="+", default=[""])
    ap.add_argument("--width", type=int, default=640); ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--eye-deg", type=float, default=12.0, help="largest eye turn of the eye sweep, degrees asked")
    ap.add_argument("--eye-direct", action="store_true", help="accepted for older commands; the client now always turns the eyeballs by the asked angle")
    ap.add_argument("--mouth-expr", default="", help="draw the mouth sweep with these expressions of the model in place of the client's `aa`, for example oh or aa+oh")
    ap.add_argument("--eye-file-maps", action="store_true", help="put the model's own range maps on eye rotation back (the client before 2026-11-30)")
    a = ap.parse_args()
    from ovfdb.score import lanes as L
    kin = Path(a.kinesics)
    Handler.roots = [HERE / "vrm_render" / "dist", kin / "web" / "public"] + ([Path(a.vrm_dir)] if a.vrm_dir else [])
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    poses, spans = sweeps(a.eye_deg)
    P = np.array(poses)
    rows = []
    for vrm in a.vrm:
        for camx in a.camx:
            for camz in a.camz:
                d = Path(a.out) / (f"{vrm}__x{camx or 'client'}_z{camz or 'client'}" + (f"__eyes{a.eye_deg:g}" + ("filemaps" if a.eye_file_maps else "client") + (f"__mouth_{a.mouth_expr.replace('+', '_')}" if a.mouth_expr else "")))
                d.mkdir(parents=True, exist_ok=True)
                url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html?vrm={vrm}" + (f"&camx={camx}" if camx else "") + (f"&camz={camz}" if camz else "") + ("&eyemap=file" if a.eye_file_maps else "") + (f"&mouthexpr={a.mouth_expr}" if a.mouth_expr else "")
                asyncio.run(render(a, url, poses, d / "calib.mp4"))
                (d / "poses.json").write_text(json.dumps({"columns": ["head yaw deg", "eye yaw deg", "blink", "mouth"], "fps": FPS, "poses": poses}))
                L.extract(d / "calib.mp4", d / "lanes", sync=False)
                face, meta = L.load(d / "lanes"); F = meta["features"]
                col = lambda name: face[:, F.index(name)].astype(np.float64)
                drawn = lambda c, sl: np.array([P[min(len(P) - 1, i * 3 + 1), c] for i in range(len(face))])[slice(sl.start // 3, sl.stop // 3)]
                read = lambda v, sl: v[slice(sl.start // 3, sl.stop // 3)]
                eye_deg = np.degrees(np.arcsin(np.clip(EYE_GAIN * col("iris_dx"), -1, 1)))

                def fit(v, c, name):
                    x, y = drawn(c, spans[name]), read(v, spans[name])
                    ok = np.isfinite(y)
                    if ok.sum() < 10 or y[ok].std() == 0:
                        return {"r": None, "slope": None, "range": None}
                    return {"r": round(float(np.corrcoef(x[ok], y[ok])[0, 1]), 3), "slope": round(float(np.polyfit(x[ok], y[ok], 1)[0]), 4),
                            "range": round(float(y[ok].max() - y[ok].min()), 4)}

                row = {"vrm": vrm, "camera_x_m": camx or "-0.2 (client)", "camera_z_m": camz or "0.52 (client)",
                       "eye_sweep_deg": a.eye_deg, "eye_direct": not a.eye_file_maps, "mouth_expr": a.mouth_expr or "aa", "eye_range_map": a.page_info.get("eyeMap"),
                       "face_found_share": round(float((face[:, 0] > 0.5).mean()), 3),
                       "mouth_open_vs_mouth": fit(col("mouth_open"), 3, "mouth"), "jawOpen_vs_mouth": fit(col("jawOpen"), 3, "mouth"),
                       "eye_deg_vs_eye_yaw": fit(eye_deg, 1, "eyes"), "head_yaw_vs_eye_yaw": fit(col("head_yaw"), 1, "eyes"),
                       "head_yaw_vs_head_yaw": fit(col("head_yaw"), 0, "head"), "eye_deg_vs_head_yaw": fit(eye_deg, 0, "head"),
                       "blink_vs_blink": fit(np.maximum(col("eyeBlinkLeft"), col("eyeBlinkRight")), 2, "blink"),
                       "eye_open_vs_blink": fit(col("eye_open"), 2, "blink"),
                       "mouth_open_vs_head_yaw": fit(col("mouth_open"), 0, "head")}
                rows.append(row)
                print(json.dumps(row), flush=True)
    out = Path(a.out) / "tracker_check.json"
    old = json.loads(out.read_text()) if out.exists() else []
    key = lambda r: (r["vrm"], r["camera_x_m"], r["camera_z_m"], r.get("eye_sweep_deg", 12.0), r.get("eye_direct", False), r.get("mouth_expr", "aa"))
    out.write_text(json.dumps([r for r in old if key(r) not in {key(x) for x in rows}] + rows, indent=1))


if __name__ == "__main__":
    main()
