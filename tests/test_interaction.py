from __future__ import annotations

import numpy as np
import pytest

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


def test_zero_mu100_is_explicitly_unsupported_by_gaussian_response() -> None:
    with pytest.raises(ValueError, match=r"\(0, 1\]"):
        gaussian_angular_resolution_sigma(5.0, 0.0)
