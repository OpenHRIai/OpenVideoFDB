from ovfdb.score import av_timing as A


def test_grid_detection():
    grid = [i / 30 for i in range(100)]
    assert A.on_30fps_grid(grid)
    vfr = [0.0, 0.042, 0.104, 0.122, 0.198, 0.244]            # WebM frame times at 1 ms resolution, about 25 per second
    assert not A.on_30fps_grid(vfr)
    assert not A.on_30fps_grid([0.0, 1 / 30])                 # too short to tell


def test_converter_of_prefers_run_meta():
    grid = [i / 30 for i in range(10)]
    assert A.converter_of({"av_chain": {"converter": "passthrough"}}, grid) == "passthrough"
    assert A.converter_of({}, grid) == "r30"
    assert A.converter_of(None, [0.0, 0.04, 0.081, 0.12]) == "passthrough"
    assert A.converter_of({}) is None


def test_chain_offset_per_provider():
    assert A.chain_video_early_ms("heygen", "r30") == 31.0
    assert A.chain_video_early_ms("anam", "r30") == 32.0
    assert A.chain_video_early_ms("tavus_cvi", "r30") == 40.0
    assert A.chain_video_early_ms("tavus_cvi", "passthrough") == 20.0
    assert A.chain_video_early_ms("gemini_live", "r30") is None
    assert A.chain_video_early_ms("heygen", None) is None


def test_flags_capture_time_stamping():
    # loopback control: every frame has a capture time, video held back 300 ms
    f = A.flags({"capture_time_share": 1.0, "video_delay_ms": [325.0, 310.0, 340.0], "same_sync_group": True})
    assert len(f) == 1 and "capture-time stamping" in f[0] and "325 ms" in f[0]
    # vendor sessions of 2026-11-23: no capture time
    assert A.flags({"has_capture_time": False, "same_sync_group": True, "audio_jitter_buffer_ms": [297.0], "video_jitter_buffer_ms": [343.0]}) == []


def test_flags_unsynchronised_playout():
    f = A.flags({"has_capture_time": False, "same_sync_group": False, "audio_jitter_buffer_ms": [122.0, 80.0, 130.0],
                 "video_jitter_buffer_ms": [34.0, 15.0, 52.0]})
    assert len(f) == 1 and "88 ms ahead of" in f[0]
    # not one group but buffers close: nothing to report
    assert A.flags({"has_capture_time": False, "same_sync_group": False, "audio_jitter_buffer_ms": 60.0, "video_jitter_buffer_ms": 40.0}) == []


def test_flags_without_report():
    assert A.flags(None) and "unchecked" in A.flags({})[0]
