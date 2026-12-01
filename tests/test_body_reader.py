"""Body reader: the fit of a robot's 3D model to a picture returns the joint angles the picture was drawn with.

Needs the `robot` extra and the Unitree G1 model (`scripts/fetch_g1_model.sh`); skipped without them.
"""
import math

import numpy as np
import pytest

pytest.importorskip("mujoco")
cv2 = pytest.importorskip("cv2")

from ovfdb.score import body_map, body_reader as R  # noqa: E402

BODY = R.UNITREE_G1
pytestmark = pytest.mark.skipif(not __import__("pathlib").Path(BODY.model).exists(), reason="G1 model not fetched")


def _picture(drawer, turn_deg, bend_deg):
    """A picture of the body at a known pose on a black background, as the reader expects it."""
    _, _, gray = drawer.draw({"waist_yaw_joint": math.radians(turn_deg), "waist_pitch_joint": math.radians(bend_deg)})
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def test_stored_cameras_and_body():
    for name in ("g1_kinesics_replay", "g1_kinesics_live"):
        cal = R.camera(name)
        assert cal["body"] == BODY.name and set(cal["camera"]) == set(R.CAM_KEYS) and cal["threshold"] > 0
    assert BODY.rest_deg().shape == (len(BODY.free),)
    # every joint the G1 channel map reads is one the reader searches
    assert set(body_map.get("g1_turn_bend").sources()) <= set(BODY.free)


def test_reads_the_pose_a_picture_was_drawn_with():
    cal = R.camera("g1_kinesics_replay")
    drawer = R.Drawer(BODY, 320, 240)
    drawer.set_camera([cal["camera"][k] for k in R.CAM_KEYS])
    for turn, bend in ((0.0, 0.0), (18.0, 0.0), (-12.0, 9.0)):
        target = R.Target(_picture(drawer, turn, bend), cal["threshold"])
        x, c = R.fit_joints(drawer, target, BODY.rest_deg(), step_deg=4.0)
        x, c = R.fit_joints(drawer, target, x, step_deg=1.5)
        read = x - BODY.rest_deg()
        assert abs(read[0] - turn) < 1.5 and abs(read[1] - bend) < 1.5, (turn, bend, read, c)


def test_match_is_best_at_the_true_camera_and_pose():
    cal = R.camera("g1_kinesics_replay")
    drawer = R.Drawer(BODY, 320, 240)
    true_cam = np.array([cal["camera"][k] for k in R.CAM_KEYS])
    drawer.set_camera(true_cam)
    target = R.Target(_picture(drawer, 0.0, 0.0), cal["threshold"])
    rest = {n: math.radians(v) for n, v in zip(BODY.free, BODY.rest_deg())}
    at_truth = R.cost(drawer, target, rest)
    turned = R.cost(drawer, target, {**rest, "waist_yaw_joint": math.radians(15.0)})
    drawer.set_camera(true_cam + np.array([10.0, 0, 0, 0, 0, 0, 0]))            # the camera 10 degrees to one side
    moved = R.cost(drawer, target, rest)
    # The match is not 0 at the truth: the picture's silhouette is its bright pixels, and the body has dark parts.
    assert at_truth < 0.3 and turned > at_truth + 0.05 and moved > at_truth + 0.05, (at_truth, turned, moved)
