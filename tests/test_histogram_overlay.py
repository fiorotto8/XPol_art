from __future__ import annotations

import math

import numpy as np
import pytest
from PIL import Image

from visualization.histogram_overlay import (
    composite_azimuth_histogram_overlay,
    render_azimuth_histogram_panel,
)


def test_progressive_panel_is_periodic_and_reveals_amber_counts() -> None:
    phis = np.linspace(0.03, 2.0 * math.pi - 0.03, 96)
    empty = np.asarray(
        render_azimuth_histogram_panel(
            phis, size=(640, 260), progress=0.0, bins=16, supersample=1
        )
    )
    filled = np.asarray(
        render_azimuth_histogram_panel(
            phis, size=(640, 260), progress=1.0, bins=16, supersample=1
        )
    )
    wrapped = np.asarray(
        render_azimuth_histogram_panel(
            phis + 4.0 * math.pi,
            size=(640, 260),
            progress=1.0,
            bins=16,
            supersample=1,
        )
    )

    np.testing.assert_array_equal(filled, wrapped)
    assert not np.array_equal(empty, filled)
    amber_pixels = (
        (filled[..., 0] > 220)
        & (filled[..., 1] > 145)
        & (filled[..., 1] < 230)
        & (filled[..., 2] < 135)
    )
    assert np.count_nonzero(amber_pixels) > 500
    assert tuple(filled[0, 0]) == (0, 0, 0, 0)


def test_supplied_fit_adds_a_cyan_cos2_curve_without_changing_samples() -> None:
    phis = np.linspace(0.0, 2.0 * math.pi, 180, endpoint=False)
    original = phis.copy()
    without_fit = np.asarray(
        render_azimuth_histogram_panel(
            phis, size=(720, 280), bins=18, supersample=1
        )
    )
    with_fit = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(720, 280),
            bins=18,
            fit_amplitude=0.55,
            fit_evpa_rad=math.radians(31.0),
            supersample=1,
        )
    )

    np.testing.assert_array_equal(phis, original)
    assert not np.array_equal(without_fit, with_fit)
    cyan_pixels = (
        (with_fit[..., 0] < 110)
        & (with_fit[..., 1] > 205)
        & (with_fit[..., 2] > 220)
        & (with_fit[..., 3] > 180)
    )
    assert np.count_nonzero(cyan_pixels) > 250


def test_angular_response_explanation_uses_supplied_fit_and_adds_ideal_curve() -> None:
    phis = np.linspace(0.0, 2.0 * math.pi, 480, endpoint=False)
    baseline = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(860, 320),
            bins=24,
            fit_amplitude=0.42,
            fit_evpa_rad=math.radians(27.0),
            supersample=1,
        )
    )
    explained = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(860, 320),
            bins=24,
            fit_amplitude=0.42,
            fit_evpa_rad=math.radians(27.0),
            explain_angular_response=True,
            supersample=1,
        )
    )

    assert not np.array_equal(baseline, explained)
    magenta_pixels = (
        (explained[..., 0] > 225)
        & (explained[..., 1] < 140)
        & (explained[..., 2] > 170)
        & (explained[..., 3] > 180)
    )
    assert np.count_nonzero(magenta_pixels) > 120

    # The pedestal is a real filled display layer, not an inferred histogram
    # baseline or a change to the supplied event sequence.
    changed_plot_pixels = np.any(
        baseline[40:225, 60:825] != explained[40:225, 60:825], axis=-1
    )
    assert np.count_nonzero(changed_plot_pixels) > 1_000


def test_declared_response_pair_can_drive_explanation_without_a_fit() -> None:
    phis = np.linspace(0.0, 2.0 * math.pi, 360, endpoint=False)
    panel = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(760, 280),
            bins=18,
            explain_angular_response=True,
            response_amplitude=0.36,
            response_evpa_rad=0.19,
            supersample=1,
        )
    )

    cyan_pixels = (
        (panel[..., 0] < 110)
        & (panel[..., 1] > 205)
        & (panel[..., 2] > 220)
        & (panel[..., 3] > 180)
    )
    magenta_pixels = (
        (panel[..., 0] > 225)
        & (panel[..., 1] < 140)
        & (panel[..., 2] > 170)
        & (panel[..., 3] > 180)
    )
    assert np.count_nonzero(cyan_pixels) > 250
    assert np.count_nonzero(magenta_pixels) > 100


def test_compositor_preserves_numpy_contract_and_validates_fit_pair() -> None:
    background = np.full((360, 800, 3), (22, 28, 45), dtype=np.uint8)
    result = composite_azimuth_histogram_overlay(
        background,
        np.linspace(0.0, 2.0 * math.pi, 72, endpoint=False),
        box=(80, 70, 720, 330),
        bins=18,
        fit_amplitude=0.4,
        fit_evpa_rad=0.2,
        supersample=1,
    )

    assert isinstance(result, np.ndarray)
    assert result.shape == background.shape
    assert result.dtype == np.uint8
    np.testing.assert_array_equal(result[0, 0], background[0, 0])
    assert not np.array_equal(result[180, 400], background[180, 400])

    pillow_result = composite_azimuth_histogram_overlay(
        Image.new("RGB", (800, 360), "black"),
        [],
        box=(80, 70, 720, 330),
        supersample=1,
    )
    assert isinstance(pillow_result, Image.Image)
    assert pillow_result.mode == "RGB"

    with pytest.raises(ValueError, match="supplied together"):
        render_azimuth_histogram_panel(
            [0.1, 0.2], fit_amplitude=0.4, fit_evpa_rad=None
        )


def test_compositor_forwards_response_explanation_and_validates_sources() -> None:
    background = np.full((360, 800, 3), (22, 28, 45), dtype=np.uint8)
    result = composite_azimuth_histogram_overlay(
        background,
        np.linspace(0.0, 2.0 * math.pi, 144, endpoint=False),
        box=(80, 70, 720, 330),
        bins=18,
        explain_angular_response=True,
        response_amplitude=0.48,
        response_evpa_rad=0.3,
        supersample=1,
    )
    magenta_pixels = (
        (result[..., 0] > 210)
        & (result[..., 1] < 150)
        & (result[..., 2] > 165)
    )
    assert np.count_nonzero(magenta_pixels) > 50

    with pytest.raises(ValueError, match="must be supplied together"):
        render_azimuth_histogram_panel(
            [0.1, 0.2],
            explain_angular_response=True,
            response_amplitude=0.4,
        )
    with pytest.raises(ValueError, match="require explain_angular_response"):
        render_azimuth_histogram_panel(
            [0.1, 0.2], response_amplitude=0.4, response_evpa_rad=0.2
        )
    with pytest.raises(ValueError, match="either the supplied fit pair"):
        render_azimuth_histogram_panel(
            [0.1, 0.2], explain_angular_response=True
        )
    with pytest.raises(ValueError, match="but not both"):
        render_azimuth_histogram_panel(
            [0.1, 0.2],
            fit_amplitude=0.4,
            fit_evpa_rad=0.2,
            explain_angular_response=True,
            response_amplitude=0.4,
            response_evpa_rad=0.2,
        )
    with pytest.raises(TypeError, match="must be a boolean"):
        render_azimuth_histogram_panel(
            [0.1, 0.2],
            fit_amplitude=0.4,
            fit_evpa_rad=0.2,
            explain_angular_response=1,  # type: ignore[arg-type]
        )


def test_inference_opacity_fades_only_supplied_interpretation() -> None:
    phis = np.linspace(0.0, 2.0 * math.pi, 480, endpoint=False)
    original = phis.copy()
    hidden = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(860, 320),
            bins=24,
            explain_angular_response=True,
            response_amplitude=0.48,
            response_evpa_rad=0.3,
            inference_opacity=0.0,
            supersample=1,
        )
    )
    visible = np.asarray(
        render_azimuth_histogram_panel(
            phis,
            size=(860, 320),
            bins=24,
            explain_angular_response=True,
            response_amplitude=0.48,
            response_evpa_rad=0.3,
            inference_opacity=1.0,
            supersample=1,
        )
    )
    black = Image.new("RGBA", (860, 320), (0, 0, 0, 255))
    hidden_composite = np.asarray(
        Image.alpha_composite(black, Image.fromarray(hidden, "RGBA"))
    )

    np.testing.assert_array_equal(phis, original)
    hidden_magenta = (
        (hidden_composite[..., 0] > 225)
        & (hidden_composite[..., 1] < 140)
        & (hidden_composite[..., 2] > 170)
    )
    visible_magenta = (
        (visible[..., 0] > 225)
        & (visible[..., 1] < 140)
        & (visible[..., 2] > 170)
        & (visible[..., 3] > 180)
    )
    assert np.count_nonzero(hidden_magenta) == 0
    assert np.count_nonzero(visible_magenta) > 100

    for invalid in (-0.01, 1.01, math.inf):
        with pytest.raises(ValueError, match="inference_opacity"):
            render_azimuth_histogram_panel(
                phis,
                inference_opacity=invalid,
            )
