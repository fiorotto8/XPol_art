from __future__ import annotations

import inspect

import numpy as np
import pytest

from scripts.render_all import _tracks_to_modulation_event_count
from visualization.scenes import (
    ACCUMULATION_INFERENCE_FULL_COUNT,
    ACCUMULATION_INFERENCE_START_COUNT,
    _accumulation_inference_opacity,
    _resolve_accumulation_event_count,
    accumulation_frame,
    stable_reconstructed_stroke_indices,
)


def _production_counts() -> np.ndarray:
    return np.asarray(
        [
            _tracks_to_modulation_event_count(index, 288, 2000)
            for index in range(288)
        ]
    )


def test_production_timeline_reveals_events_without_pre_hold_repeats() -> None:
    counts = _production_counts()
    np.testing.assert_array_equal(counts[:40], np.arange(1, 41))
    assert counts[216] == 2000
    assert np.all(np.diff(counts[:217]) > 0)

    later_increments = np.diff(counts[39:217])
    assert set(later_increments) == {11, 12}
    assert int(np.ptp(later_increments)) == 1


def test_production_timeline_has_exact_three_second_final_hold() -> None:
    counts = _production_counts()
    assert counts[215] < 2000
    np.testing.assert_array_equal(counts[216:], np.full(72, 2000))


def test_native_60fps_and_preview_30fps_preserve_event_timing() -> None:
    master = np.array([_tracks_to_modulation_event_count(i, 720, 2000) for i in range(720)])
    preview = np.array([_tracks_to_modulation_event_count(i, 360, 2000) for i in range(360)])
    np.testing.assert_array_equal(master[::2], preview)
    assert set(master[:100]) == set(range(1, 41))
    assert master[539] < 2000
    np.testing.assert_array_equal(master[540:], np.full(180, 2000))
    assert np.all(np.diff(master) >= 0)


def test_final_hold_keeps_all_encoded_frames_without_rerendering(monkeypatch, tmp_path) -> None:
    from dataclasses import replace
    from types import SimpleNamespace
    from scripts import render_all

    scene_counts = []
    encoded_counts = []

    def scene(progress, *, visible_event_count, **kwargs):
        scene_counts.append(visible_event_count)
        return visible_event_count

    class Encoder:
        def __init__(self, path, *args):
            self.path = path.with_suffix(".part.mp4")

        def write(self, frame):
            encoded_counts.append(frame)

        def finish(self, *, promote):
            self.path.write_bytes(b"encoder stub")
            return self.path

    monkeypatch.setattr(render_all, "make_accumulation_data", lambda: SimpleNamespace(phis=np.zeros(2000)))
    monkeypatch.setattr(render_all, "accumulation_frame", scene)
    monkeypatch.setattr(render_all, "RawVideoEncoder", Encoder)
    monkeypatch.setattr(render_all, "validate_encoded_video", lambda *args, **kwargs: None)
    quality = replace(render_all.QUALITIES["production"], fps=60, video_size=(16, 16))
    render_all.render_animation("tracks_to_modulation_animation", quality, tmp_path)
    assert len(encoded_counts) == 720
    assert encoded_counts[540:] == [2000] * 180
    assert scene_counts.count(2000) == 1
    assert encoded_counts[:540] == scene_counts[:-1]


@pytest.mark.parametrize("invalid", [0, 2001])
def test_visible_event_count_override_rejects_out_of_range_values(invalid: int) -> None:
    with pytest.raises(ValueError, match="visible_event_count"):
        _resolve_accumulation_event_count(0.5, 2000, invalid)


@pytest.mark.parametrize("invalid", [1.5, True, "17"])
def test_visible_event_count_override_requires_an_integer(invalid: object) -> None:
    with pytest.raises(TypeError, match="integer"):
        _resolve_accumulation_event_count(0.5, 2000, invalid)  # type: ignore[arg-type]


def test_visible_event_count_override_is_optional_and_exact() -> None:
    parameter = inspect.signature(accumulation_frame).parameters["visible_event_count"]
    assert parameter.default is None
    assert _resolve_accumulation_event_count(0.0, 2000) == 1
    assert _resolve_accumulation_event_count(1.0, 2000) == 2000
    assert _resolve_accumulation_event_count(0.0, 2000, 317) == 317


def test_reconstructed_stroke_selection_is_stable_and_bounded() -> None:
    previous: set[int] = set()
    for count in range(1, 2001):
        selected = stable_reconstructed_stroke_indices(count, 2000)
        current = set(selected.tolist())
        assert previous <= current
        assert len(current) <= 135
        previous = current

    np.testing.assert_array_equal(
        stable_reconstructed_stroke_indices(40, 2000),
        np.arange(40),
    )
    final = stable_reconstructed_stroke_indices(2000, 2000)
    assert len(final) == 135
    np.testing.assert_array_equal(
        final,
        stable_reconstructed_stroke_indices(2000, 2000),
    )


def test_inference_reveal_is_smooth_monotonic_and_presentation_only() -> None:
    counts = np.arange(1, 2001)
    opacity = np.asarray(
        [_accumulation_inference_opacity(int(count)) for count in counts]
    )

    assert opacity[ACCUMULATION_INFERENCE_START_COUNT - 1] == 0.0
    assert 0.0 < opacity[ACCUMULATION_INFERENCE_START_COUNT] < 0.001
    assert opacity[ACCUMULATION_INFERENCE_FULL_COUNT - 1] == 1.0
    assert np.all(np.diff(opacity) >= 0.0)
    assert np.all((0.0 <= opacity) & (opacity <= 1.0))
