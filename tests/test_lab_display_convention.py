from __future__ import annotations

import math

import numpy as np
import pytest

from visualization.scenes import (
    LAB_PHOTON_DIRECTION,
    LAB_TRANSVERSE_REFERENCE,
    kinetic_energy,
    make_interaction_events,
)
from xpol_art import (
    photon_frame,
    rotate_lab_to_local,
    rotate_local_to_lab,
    sample_sauter_k,
)


def _wrapped_angle_difference(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    return np.angle(np.exp(1.0j * (first - second)))


def test_top_down_lab_frame_is_explicit_and_right_handed() -> None:
    np.testing.assert_array_equal(LAB_PHOTON_DIRECTION, (0.0, 0.0, -1.0))
    np.testing.assert_array_equal(LAB_TRANSVERSE_REFERENCE, (1.0, 0.0, 0.0))

    basis = photon_frame(LAB_PHOTON_DIRECTION, LAB_TRANSVERSE_REFERENCE)
    expected = np.column_stack(
        (
            np.array((1.0, 0.0, 0.0)),
            np.array((0.0, -1.0, 0.0)),
            np.array((0.0, 0.0, -1.0)),
        )
    )
    np.testing.assert_allclose(basis, expected, atol=2.0e-15)
    np.testing.assert_allclose(np.cross(basis[:, 0], basis[:, 1]), basis[:, 2])
    assert np.linalg.det(basis) == pytest.approx(1.0, abs=2.0e-15)


def test_top_down_rotation_preserves_theta_and_phi_roundtrip() -> None:
    theta = np.array((0.17, 0.63, 1.19, 1.73, 2.42, 2.91))
    phi = np.array((-2.75, -1.08, -0.21, 0.58, 1.91, 2.77))
    local = np.column_stack(
        (
            np.sin(theta) * np.cos(phi),
            np.sin(theta) * np.sin(phi),
            np.cos(theta),
        )
    )

    lab = rotate_local_to_lab(
        local, LAB_PHOTON_DIRECTION, LAB_TRANSVERSE_REFERENCE
    )
    recovered = rotate_lab_to_local(
        lab, LAB_PHOTON_DIRECTION, LAB_TRANSVERSE_REFERENCE
    )
    np.testing.assert_allclose(recovered, local, atol=2.0e-15)

    recovered_theta = np.arccos(np.clip(recovered[:, 2], -1.0, 1.0))
    recovered_phi = np.arctan2(recovered[:, 1], recovered[:, 0])
    np.testing.assert_allclose(recovered_theta, theta, atol=2.0e-15)
    np.testing.assert_allclose(
        _wrapped_angle_difference(recovered_phi, phi), 0.0, atol=2.0e-15
    )


def test_interaction_vertices_are_attenuation_biased_toward_top_entrance() -> None:
    events = make_interaction_events(count=2048, seed=830)
    vertices = np.stack([event.vertex for event in events])

    assert np.all(vertices[:, 2] >= -1.8)
    assert np.all(vertices[:, 2] <= 1.8)
    assert np.mean(vertices[:, 2]) > 0.0


def test_interaction_directions_recover_the_sampled_photon_local_vectors() -> None:
    count = 512
    seed = 830
    events = make_interaction_events(count=count, seed=seed)
    directions_lab = np.stack([event.direction for event in events])
    recovered_local = rotate_lab_to_local(
        directions_lab, LAB_PHOTON_DIRECTION, LAB_TRANSVERSE_REFERENCE
    )
    expected_local = sample_sauter_k(
        kinetic_energy(6.0),
        polarization=0.78,
        evpa_rad=math.radians(24.0),
        size=count,
        rng=np.random.default_rng(seed),
    )

    np.testing.assert_allclose(recovered_local, expected_local, atol=2.0e-15)
    np.testing.assert_allclose(
        np.linalg.norm(directions_lab, axis=1), 1.0, atol=3.0e-15
    )
    np.testing.assert_allclose(
        rotate_local_to_lab(
            recovered_local, LAB_PHOTON_DIRECTION, LAB_TRANSVERSE_REFERENCE
        ),
        directions_lab,
        atol=2.0e-15,
    )
