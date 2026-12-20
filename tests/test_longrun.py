import json

import numpy as np
import pytest

from barrier.irregular import CLIP, OUTPUT, rebase
from barrier.loads import envelopes, read_csv, realization
from barrier.longrun import DESTINATION, HZ, statistics, wave_statistics
from barrier.mooring import IDS
from barrier.peaks import window
from barrier.simulate import FPS
from barrier.spectrum import kinematics


def test_single_sample_spike_and_adjacent_inclusive_windows():
    top = np.zeros((2 * HZ + 1, len(IDS)))
    top[HZ - 1, 2] = 180
    top[HZ, 2] = 125
    eta = np.zeros(2 * FPS + 1)
    full = statistics(top, eta, 0)
    assert (full["peak_240hz_N"], full["peak_24hz_N"], full["line"]) == (180, 125, "O3")
    bands = envelopes(top[::10], eta, FPS)
    np.testing.assert_allclose(bands[:, 0, 1], [125, 125])
    np.testing.assert_allclose(bands[:, 3, 1], [125, 125])
    assert wave_statistics(eta)["max_upcrossing_height_m"] is None
    with pytest.raises(ValueError, match="Invalid line"):
        envelopes(top[::10], eta[:-1], FPS)


def test_peak_intervals_clamp_at_either_record_boundary():
    assert window(0.0, 1800) == range(0, CLIP * FPS + 1)
    assert window(900, 1800).start == 890 * FPS
    assert window(1799.999, 1800)[-1] == 1800 * FPS
    with pytest.raises(ValueError, match="Invalid peak"):
        window(20, 19)
    with pytest.raises(ValueError, match="Incomplete"):
        rebase({"frames": [{"t_s": 1.0}]}, 24, 1800)


def test_archives_match_component_peaks_directions_and_every_clipped_frame():
    refs = read_csv(OUTPUT / "summary.csv")
    assert len(refs) == 12
    for ref in refs:
        name = ref["case"].removeprefix("swan-") + "-" + ref["seed"]
        stem = DESTINATION / name
        record = realization(stem, ref)
        full = record["spans"][0]
        peaks = read_csv(stem.with_suffix(".components.csv"))
        assert len(peaks) == 11
        values = peaks[0]
        assert float(values["rope_N"]) == full["top"]
        assert float(values["rope_s"]) == full["t"]
        assert values["rope_line"] == full["line"]
        assert np.hypot(
            float(values["horizontal_at_anchor_peak_N"]), float(values["vertical_at_anchor_peak_N"])
        ) == pytest.approx(float(values["anchor_N"]), abs=0.02)
        for metric in ("anchor", "upper", "lower", "axial", "contact", "post_down"):
            key = f"{metric}_N"
            assert float(values[key]) == max(float(p[key]) for p in peaks[1:])
        with np.load(stem.with_suffix(".npz"), allow_pickle=False) as data:
            stored = json.loads((DESTINATION.parent / "peaks" / (name + ".json")).read_text())
            start = round(stored["excerpt_start_s"] * FPS)
            assert stored["peak_240hz_N"] == full["top"]
            assert stored["peak_240hz_time_s"] == full["t"]
            assert stored["peak_240hz_line"] == full["line"]
            frames = stored["frames"]
            assert len(frames) == CLIP * FPS + 1
            for field, linekey in [
                ("top_N", "tension_N"),
                ("upper_N", "bridle_upper_N"),
                ("lower_N", "bridle_lower_N"),
                ("contact_N", "contact_N"),
                ("anchor_horizontal_N", "anchor_horizontal_N"),
                ("anchor_vertical_N", "anchor_vertical_N"),
            ]:
                series = data[field]
                np.testing.assert_allclose(
                    series[start : start + len(frames)],
                    [[leg[linekey] for leg in frame["lines"]] for frame in frames],
                    rtol=0,
                    atol=0.056,
                )
            xx = np.array(frames[0]["boom"])[:, 0]
            wave = kinematics(stored["wave"], xx, stored["depth_m"], 1)
            for f in frames[::FPS]:
                _, y, z = np.array(f["boom"]).T
                elevation, _ = wave(y, f["t_s"])
                np.testing.assert_allclose(elevation, z, atol=0.001)
