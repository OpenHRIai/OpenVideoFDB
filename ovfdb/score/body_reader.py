"""Body reader (prototype): a robot's joint angles from video, by fitting its published 3D model to each picture.

The cue judge reads a face track. A body without a face is scored through two parts that stand in for the face
tracker (`docs/protocol.md` section 11):

    video -> body reader (this module: pixels -> joint angles) -> channel map (`body_map`) -> face track -> cue judge

The reader gets pixels and the robot's public model file, and nothing from the agent. For each picture it searches
for the joint angles at which a drawing of the model matches the picture, and reports them in degrees from the
body's rest pose. Which joints are searched is declared per body (`BODIES`); the first body is the Unitree G1 with
its waist turn and bend, right shoulder pitch and right elbow.

Match between a picture and a drawing of the model (lower is better):
    1 - overlap of the two silhouettes (intersection over union)
    + 0.5 x the mean distance, in pixels and cut off at 10, from each edge of the drawing to the nearest edge in the
      picture, divided by 10
The picture's silhouette is the largest region brighter than a threshold, so the reader needs a dark background.

Steps (`scripts/body_reader.py`):
    calibrate   the camera (direction, distance, aim point, field of view) from one picture of the body at rest
    check       known-pose check: read pictures of the body holding known joint angles
    run         every clip of a run folder: <clip>/agent.mp4 -> <clip>/lanes/body.npz

`lanes/body.npz` holds `joints` (names), `joints_deg` (T, joints) in degrees from the rest pose at 10 pictures per
second, `cost` (T,), `t`, `fps` and `reused`; `scripts/body_face_track.py` turns it into the face track.

Limits: a dark background; a fixed camera, calibrated once per view; one body in the picture; the search is local,
so a movement of tens of degrees between two pictures can be lost (the search is then repeated from the rest
pose). Needs the `robot` extra (MuJoCo, OpenCV), ffprobe, and the body's model file (`scripts/fetch_g1_model.sh`).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import mujoco
import numpy as np
from scipy.optimize import minimize

CAM_KEYS = ["azimuth_deg", "elevation_deg", "distance_m", "lookat_x_m", "lookat_y_m", "lookat_z_m", "fovy_deg"]
HZ = 10.0
CAMERAS = Path(__file__).resolve().parent / "body_cameras"


@dataclass(frozen=True)
class Body:
    """What the reader needs to know about a body."""
    name: str
    model: str                                    # MuJoCo scene file; `model_path` resolves it
    model_env: str                                # environment variable that overrides `model`
    keyframe: str                                 # the model's keyframe the pose starts from
    rest: dict = field(default_factory=dict)      # joints held at these angles (radians) unless searched
    free: tuple = ()                              # the joints the reader searches, in the order of `joints_deg`

    def model_path(self) -> Path:
        p = Path(os.environ.get(self.model_env, self.model))
        if not p.exists():
            raise FileNotFoundError(f"model of {self.name} not found at {p}: run scripts/fetch_g1_model.sh, or set {self.model_env}")
        return p

    def rest_deg(self) -> np.ndarray:
        return np.array([math.degrees(self.rest.get(j, 0.0)) for j in self.free])


#: Unitree G1 (MuJoCo Menagerie, BSD-3-Clause), standing, arms as the pipecat-kinesics client holds them at rest.
UNITREE_G1 = Body(
    name="unitree_g1",
    model="data/models/mujoco_menagerie/unitree_g1/scene.xml",
    model_env="OVFDB_G1_MODEL",
    keyframe="stand",
    rest={"left_shoulder_pitch_joint": 0.15, "left_shoulder_roll_joint": 0.15, "left_shoulder_yaw_joint": 0.0, "left_elbow_joint": 1.1,
          "right_shoulder_pitch_joint": 0.15, "right_shoulder_roll_joint": -0.15, "right_shoulder_yaw_joint": 0.0, "right_elbow_joint": 1.1},
    free=("waist_yaw_joint", "waist_pitch_joint", "right_shoulder_pitch_joint", "right_elbow_joint"),
)
BODIES = {"unitree_g1": UNITREE_G1}


def camera(name_or_path: str) -> dict:
    """A stored camera calibration by name (`body_cameras/<name>.json`) or by path."""
    p = CAMERAS / f"{name_or_path}.json"
    return json.loads((p if p.exists() else Path(name_or_path)).read_text())


class Drawer:
    """Draws the model at given joint angles and camera; returns silhouette and edges."""

    def __init__(self, body: Body, width: int, height: int):
        self.body = body
        self.model = mujoco.MjModel.from_xml_path(str(body.model_path()))
        self.model.vis.global_.offwidth, self.model.vis.global_.offheight = width, height
        self.data = mujoco.MjData(self.model)
        self.key = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_KEY, body.keyframe)
        self.rgb = mujoco.Renderer(self.model, height, width)
        self.seg = mujoco.Renderer(self.model, height, width)
        self.seg.enable_segmentation_rendering()
        self.cam = mujoco.MjvCamera()
        self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.robot_geom = np.array([self.model.geom_bodyid[g] != 0 for g in range(self.model.ngeom)])
        self.fast = False           # True: one drawing per try (part borders as edges) instead of two (drawn picture's edges)

    def adr(self, name: str) -> int:
        return self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name)]

    def set_camera(self, c) -> None:
        self.cam.azimuth, self.cam.elevation, self.cam.distance = float(c[0]), float(c[1]), float(c[2])
        self.cam.lookat[:] = c[3:6]
        self.model.vis.global_.fovy = float(c[6])

    def draw(self, joints_rad: dict):
        mujoco.mj_resetDataKeyframe(self.model, self.data, self.key)
        for n, v in {**self.body.rest, **joints_rad}.items():
            self.data.qpos[self.adr(n)] = v
        mujoco.mj_forward(self.model, self.data)
        self.seg.update_scene(self.data, self.cam)
        ids = self.seg.render()
        geom = ids[:, :, 0]
        mask = (ids[:, :, 1] == int(mujoco.mjtObj.mjOBJ_GEOM)) & (geom >= 0) & self.robot_geom[np.clip(geom, 0, None)]
        if self.fast:
            # edges without a second drawing: the outline, and the borders between the model's parts
            g = np.where(mask, geom, -1)
            edges = np.zeros_like(mask)
            edges[:, 1:] |= g[:, 1:] != g[:, :-1]
            edges[1:, :] |= g[1:, :] != g[:-1, :]
            return mask, edges, None
        self.rgb.update_scene(self.data, self.cam)
        gray = cv2.cvtColor(self.rgb.render(), cv2.COLOR_RGB2GRAY)
        gray[~mask] = 0
        return mask, cv2.Canny(gray, 50, 150) > 0, gray


class Target:
    """One picture: the body's silhouette (the largest bright region) and the distance to its nearest edge."""

    def __init__(self, frame_bgr: np.ndarray, threshold: int):
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        mask = cv2.morphologyEx((gray > threshold).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, stats, _ = cv2.connectedComponentsWithStats(mask)
        if n > 1:
            mask = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
        self.mask = mask > 0
        g = gray.copy()
        g[~cv2.dilate(mask, np.ones((5, 5), np.uint8)).astype(bool)] = 0
        self.edge_dist = np.minimum(cv2.distanceTransform((~(cv2.Canny(g, 50, 150) > 0)).astype(np.uint8), cv2.DIST_L2, 3), 10.0)
        self.gray = gray


def cost(drawer: Drawer, target: Target, joints_rad: dict) -> float:
    mask, edges, _ = drawer.draw(joints_rad)
    union = (mask | target.mask).sum()
    iou = (mask & target.mask).sum() / union if union else 0.0
    chamfer = float(target.edge_dist[edges].mean()) if edges.any() else 10.0
    return (1.0 - iou) + 0.5 * chamfer / 10.0


def shrink(img: np.ndarray, scale: float) -> np.ndarray:
    return img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


def fit_joints(drawer: Drawer, target: Target, start_deg: np.ndarray, step_deg: float = 3.0, maxfev: int = 160):
    """Search the body's free joints from `start_deg`. Returns (angles in degrees, match cost)."""
    free = drawer.body.free

    def f(x):
        return cost(drawer, target, {n: math.radians(v) for n, v in zip(free, x)})
    simplex = np.vstack([start_deg] + [start_deg + step_deg * np.eye(len(free))[i] for i in range(len(free))])
    r = minimize(f, start_deg, method="Nelder-Mead", options={"initial_simplex": simplex, "xatol": 0.1, "fatol": 1e-4, "maxfev": maxfev})
    return r.x, float(r.fun)


def overlay(drawer: Drawer, target: Target, joints_deg, path) -> None:
    """The picture with the fitted model's edges drawn in green, for a look at a fit."""
    _, edges, _ = drawer.draw({n: math.radians(v) for n, v in zip(drawer.body.free, joints_deg)})
    img = cv2.cvtColor(target.gray, cv2.COLOR_GRAY2BGR)
    img[edges] = (0, 255, 0)
    cv2.imwrite(str(path), img)


def picture(path: str, at_s: float = 1.0) -> np.ndarray:
    """An image file, or the picture of a video at `at_s` seconds."""
    if str(path).lower().endswith((".png", ".jpg", ".jpeg")):
        return cv2.imread(str(path))
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * at_s)
    ok, f = cap.read()
    if not ok:
        raise SystemExit(f"no picture at {at_s} s in {path}")
    return f


def calibrate(body: Body, frame_bgr: np.ndarray, threshold: int = 28, log=print) -> tuple[dict, Drawer, Target]:
    """The camera from one picture of the body at rest: several starting views in front of the body, best match kept."""
    target = Target(frame_bgr, threshold)
    h, w = target.gray.shape
    drawer = Drawer(body, w, h)
    q = {n: math.radians(v) for n, v in zip(body.free, body.rest_deg())}
    best = None
    for az in (150.0, 165.0, 180.0, 195.0, 210.0):
        for dist in (1.0, 1.4):
            x0 = np.array([az, -8.0, dist, 0.0, 0.0, 1.05, 35.0])

            def f(x):
                if not (0.4 < x[2] < 4 and 10 < x[6] < 70 and -60 < x[1] < 30):
                    return 2.0
                drawer.set_camera(x)
                return cost(drawer, target, q)
            simplex = np.vstack([x0] + [x0 + d * np.eye(7)[i] for i, d in enumerate([8, 5, 0.2, 0.08, 0.08, 0.08, 6])])
            r = minimize(f, x0, method="Nelder-Mead", options={"initial_simplex": simplex, "xatol": 0.01, "fatol": 1e-5, "maxfev": 700})
            log(f"start azimuth {az:.0f} distance {dist}: cost {r.fun:.4f}")
            if best is None or r.fun < best.fun:
                best = r
    drawer.set_camera(best.x)
    cal = {"body": body.name, "camera": dict(zip(CAM_KEYS, map(float, best.x))), "cost": float(best.fun), "threshold": threshold}
    return cal, drawer, target


def check_poses(body: Body, folder: str | Path, cal: dict, scale: float = 1.0, fast: bool = False, log=print) -> dict:
    """Known-pose check: read a folder of pictures of the body holding known joint angles.

    `<folder>/poses.json` lists, per picture, `file` and `actual`: the angles of the body's free joints in the
    picture, in degrees from the rest pose. A joint that moves by less than 1 degree over the pictures is not checked. Every search starts from the rest pose, not from the previous picture's answer. Returns,
    per joint, the degrees read per degree drawn, the offset, the correlation and the errors."""
    d = Path(folder)
    poses = json.loads((d / "poses.json").read_text())
    first = shrink(cv2.imread(str(d / poses[0]["file"])), scale)
    drawer = Drawer(body, first.shape[1], first.shape[0])
    drawer.fast = fast
    drawer.set_camera([cal["camera"][k] for k in CAM_KEYS])
    for r in poses:
        target = Target(shrink(cv2.imread(str(d / r["file"])), scale), cal["threshold"])
        x, c = fit_joints(drawer, target, body.rest_deg(), step_deg=4.0)
        x, c = fit_joints(drawer, target, x, step_deg=1.5)              # second search from the first answer
        r["read"], r["cost"] = [float(v) for v in x], c          # absolute angles, in degrees
    actual = np.array([r["actual"] for r in poses]); read = np.array([r["read"] for r in poses]) - body.rest_deg()
    out = {"pictures": len(poses), "joints": {}, "poses": poses}
    for j, name in enumerate(body.free[: actual.shape[1]]):
        if np.ptp(actual[:, j]) < 1.0:               # a joint that was not moved in the pictures is not checked
            continue
        err = read[:, j] - actual[:, j]
        slope, offset = np.polyfit(actual[:, j], read[:, j], 1)
        out["joints"][name] = {"read_per_degree": float(slope), "offset_deg": float(offset),
                               "r": float(np.corrcoef(actual[:, j], read[:, j])[0, 1]),
                               "error_median_deg": float(np.median(np.abs(err))), "error_largest_deg": float(np.abs(err).max())}
        log(f"{name}: {slope:.3f} degrees read per degree drawn, offset {offset:.2f} degrees, r {out['joints'][name]['r']:.4f}, "
            f"error median {np.median(np.abs(err)):.2f} degrees, largest {np.abs(err).max():.2f} degrees ({len(poses)} pictures)")
    return out


def frame_times(video: str) -> list[float]:
    """The presentation time of every picture of the video, in seconds from the container start (ffprobe)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", video],
                         capture_output=True, text=True).stdout
    return [float(v.strip(",")) for v in out.split() if v.strip(",")]


_DRAWERS: dict = {}


def read_clip(body: Body, video: str, cal: dict, scale: float = 0.5, fps: float = HZ, maxfev: int = 90):
    """One video -> (t, joints_deg (T, joints) from the rest pose, cost (T,), rows that kept an earlier answer).

    Row k is the first picture whose presentation time falls in [k / fps, (k + 1) / fps), as in the face tracker
    (`ovfdb.score.lanes`). A recording made in a browser has no picture where nothing changed on the canvas; a row
    without a picture keeps the answer of the last picture, which is what was on screen. Each search starts from the
    previous picture's answer; when the match is poor it is repeated from the rest pose and the better of the two is
    kept."""
    cap = cv2.VideoCapture(video)
    pts = frame_times(video)
    bins = [int(np.floor(t * fps + 1e-6)) for t in pts]
    first = {}
    for n, k in enumerate(bins):
        first.setdefault(k, n)
    take = {n: k for k, n in first.items()}          # picture number -> the row it fills
    rest = body.rest_deg()
    x = rest.copy(); rows = []; i = 0; drawer = None; good = None; ref = None; reused = 0; c = 0.0

    def fill(upto: int):
        """Rows before `upto` that had no picture keep the last answer."""
        nonlocal reused
        while len(rows) < upto:
            rows.append([len(rows) / fps, *x, c]); reused += 1

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        k = take.get(i)
        i += 1
        if k is None:
            continue
        fill(k)
        frame = shrink(frame, scale)
        if drawer is None:
            key = (body.name, frame.shape[1], frame.shape[0])
            if key not in _DRAWERS:
                _DRAWERS[key] = Drawer(body, frame.shape[1], frame.shape[0])
                _DRAWERS[key].fast = True
            drawer = _DRAWERS[key]
            drawer.set_camera([cal["camera"][n] for n in CAM_KEYS])
        # A picture that does not differ from the last one searched keeps that answer (the body is still most of
        # the time): mean difference under 0.4 grey levels and 99.9 % of pixels within 8.
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.int16)
        if ref is not None:
            diff = np.abs(gray - ref)
            if diff.mean() < 0.4 and np.percentile(diff, 99.9) < 8:
                rows.append([k / fps, *x, c]); reused += 1
                continue
        ref = gray
        target = Target(frame, cal["threshold"])
        x, c = fit_joints(drawer, target, x, step_deg=3.0, maxfev=maxfev)
        if good is not None and c > 1.25 * good:
            x2, c2 = fit_joints(drawer, target, rest, step_deg=5.0, maxfev=maxfev)
            if c2 < c:
                x, c = x2, c2
        good = c if good is None else 0.95 * good + 0.05 * min(c, 1.25 * good)
        rows.append([k / fps, *x, c])
    if pts:
        fill(int(np.floor(pts[-1] * fps + 1e-6)) + 1)
    arr = np.array(rows)
    n = len(body.free)
    return arr[:, 0], arr[:, 1:1 + n] - rest, arr[:, -1], reused


def _one(job):
    body_name, video, dst, cal, scale = job
    body = BODIES[body_name]
    t0 = time.time()
    t, joints, c, reused = read_clip(body, video, cal, scale)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    np.savez(dst, t=t, joints_deg=joints, cost=c, joints=list(body.free), fps=HZ, reused=reused)
    return f"{Path(video).parent.name}: {len(t)} pictures ({reused} unchanged, answer kept), cost median {np.median(c):.3f}, {time.time() - t0:.0f} s"


def read_run(body: Body, run_dir: str | Path, cal: dict, scale: float = 0.5, workers: int = 6, limit: int = 0, force: bool = False,
             log=print) -> int:
    """Every clip of a run folder: <clip>/agent.mp4 -> <clip>/lanes/body.npz. Clips already read are skipped."""
    from multiprocessing import get_context
    clips = sorted(p.parent for p in Path(run_dir).glob("*/agent.mp4"))
    jobs = [(body.name, str(c / "agent.mp4"), str(c / "lanes" / "body.npz"), cal, scale) for c in clips
            if force or not (c / "lanes" / "body.npz").exists()]
    jobs = jobs[:limit] if limit else jobs
    log(f"{len(clips)} clips, {len(jobs)} to read, {workers} processes")
    if workers <= 1:
        for j in jobs:
            log(_one(j))
    else:
        with get_context("spawn").Pool(workers) as pool:
            for line in pool.imap_unordered(_one, jobs):
                log(line)
    return len(jobs)
