"""WS11: pure helpers of the fugubook fetch and pilot scripts (no media, no network)."""

import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pilot = _load("fugubook_pilot")
fetch = _load("fugubook_fetch")


def test_vendor_of():
    assert pilot.vendor_of("HeyGen Pedro 3") == "heygen"
    assert pilot.vendor_of("Heygen Alessandra") == "heygen"
    assert pilot.vendor_of("Tavus Gabby ") == "tavus"
    assert pilot.vendor_of("Avaturn senior engineer Sophia 4") == "avaturn"
    assert pilot.vendor_of("Anam Astrid 2 copy") == "anam"
    assert pilot.vendor_of("agent_a") == "unnamed"
    assert pilot.vendor_of(None) == "unnamed"


def test_pick_files_prefers_mp4_and_needs_both_sides():
    f = {n: (1, "t") for n in ("track_a.mp4", "track_a.webm", "track_b.webm", "lanes_a.json", "mixed.mp4")}
    assert fetch.pick_files(f) == ["track_a.mp4", "track_b.webm", "lanes_a.json"]
    assert fetch.pick_files(f, also_webm=True) == ["track_a.mp4", "track_a.webm", "track_b.webm", "lanes_a.json"]
    assert fetch.pick_files({"track_a.mp4": (1, "t"), "transcript.json": (1, "t")}) is None


def test_to_grid_interpolates_and_blanks_gaps():
    t = np.array([0.0, 0.04, 0.08, 1.0, 1.04])
    v = np.array([0.0, 4.0, 8.0, 100.0, 104.0])
    g = pilot.to_grid(t, v, n=110)
    assert np.allclose(g[:9], np.arange(9))            # 100 Hz samples of a 100-per-second ramp
    assert np.isnan(g[9:100]).all()                    # the 0.92 s hole is not bridged
    assert np.isclose(g[102], 102.0) and np.isnan(g[105:]).all()


def _synthetic(shift_s, n=6000, hz=100, seed=0):
    """Loudness with syllable-like bursts and a mouth track that follows it ``shift_s`` later, plus noise."""
    rng = np.random.default_rng(seed)
    env = np.zeros(n)
    for start in np.arange(100, n - 100, 37):
        if rng.random() < 0.6:
            env[start: start + int(rng.integers(8, 20))] = rng.uniform(0.3, 1.0)
    k = round(shift_s * hz)
    mouth = np.roll(np.log1p(200 * env), k) + rng.normal(0, 0.3, n)
    return mouth, env


def test_offset_recovers_sign_and_size():
    mask = np.ones(6000, bool)
    for shift in (-0.40, 0.0, 0.67):
        mouth, env = _synthetic(shift)
        off, r = pilot.offset_s(mouth, env, mask)
        assert abs(off - shift) <= 0.015, (shift, off)   # positive = the mouth trails the sound
        assert r > 0.5


def test_offset_needs_enough_speech_and_variation():
    mouth, env = _synthetic(0.2)
    few = np.zeros(6000, bool)
    few[:300] = True                                     # 3 s of speech
    assert pilot.offset_s(mouth, env, few) is None
    assert pilot.offset_s(np.zeros(6000), env, np.ones(6000, bool)) is None


def test_speech_mask_pads_regions():
    m = pilot.speech_mask([(1.0, 2.0)], n=400, pad_s=0.5)
    assert not m[49] and m[50] and m[250] and not m[251]


def test_half_time():
    t = np.round(np.arange(-2.0, 0.5 + 1e-9, 0.01), 2)
    curve = np.clip((t + 0.8) / 0.8, 0, None)            # opens linearly from -0.8 s, value 1 at 0
    assert abs(pilot.half_time(curve, t) + 0.4) <= 0.011
    assert pilot.half_time(np.zeros_like(t), t) is None  # a mouth that is not open at the first sound
