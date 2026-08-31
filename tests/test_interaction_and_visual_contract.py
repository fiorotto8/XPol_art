from __future__ import annotations

import numpy as np
import pytest

from visualization.art_style import draw_text, track_polyline
from xpol_art import (
    OXYGEN_K_BINDING_KEV,
    gaussian_angular_resolution_sigma,
    photoelectron_kinetic_energy,
    sample_conditional_interaction_depths,
)


def test_shell_energy_balance_and_edge_validation() -> None:
    kinetic = photoelectron_kinetic_energy(6.0, OXYGEN_K_BINDING_KEV)
    assert kinetic + OXYGEN_K_BINDING_KEV == pytest.approx(6.0)
    with pytest.raises(ValueError, match="above"):
        photoelectron_kinetic_energy(0.5, OXYGEN_K_BINDING_KEV)


def test_conditional_depths_are_reproducible_and_inside_cell() -> None:
    first = sample_conditional_interaction_depths(
        -1.8, 1.8, 1.15, 10000, np.random.default_rng(3)
    )
    second = sample_conditional_interaction_depths(
        -1.8, 1.8, 1.15, 10000, np.random.default_rng(3)
    )
    np.testing.assert_array_equal(first, second)
    assert np.all(first >= -1.8)
    assert np.all(first <= 1.8)
    assert np.mean(first) < 0.0  # exponential attenuation favors the entrance


def test_stylized_track_preserves_true_initial_tangent() -> None:
    vertex = np.array((0.2, -0.4, 0.8))
    direction = np.array((0.3, 0.7, -0.2))
    direction /= np.linalg.norm(direction)
    track = track_polyline(
        vertex,
        direction,
        1.4,
        np.random.default_rng(9),
        points=24,
        scatter=0.3,
    )
    first = track[1] - track[0]
    first /= np.linalg.norm(first)
    np.testing.assert_allclose(first, direction, atol=2.0e-15)


def test_zero_mu100_is_explicitly_unsupported_by_gaussian_response() -> None:
    with pytest.raises(ValueError, match=r"\(0, 1\]"):
        gaussian_angular_resolution_sigma(5.0, 0.0)


def test_text_alpha_is_composited_before_returning_rgb() -> None:
    background = np.zeros((120, 360, 3), dtype=np.uint8)
    hidden = draw_text(background, "inference", (20, 60), 32, alpha=0)
    half = draw_text(background, "inference", (20, 60), 32, alpha=128)
    full = draw_text(background, "inference", (20, 60), 32, alpha=255)

    np.testing.assert_array_equal(hidden, background)
    assert np.count_nonzero(half) > 0
    assert np.max(half) < np.max(full)
