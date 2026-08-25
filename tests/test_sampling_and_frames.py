from __future__ import annotations

import math

import numpy as np
import pytest

from xpol_art import (
    gaussian_angular_resolution_sigma,
    photon_frame,
    rotate_lab_to_local,
    rotate_local_to_lab,
    sample_reconstructed_azimuths,
    sample_sauter_k,
    sample_sauter_mu_phi,
    sauter_intrinsic_analyzing_power,
    smear_axial_azimuths,
)


def test_seeded_sauter_sampling_is_reproducible() -> None:
    first = sample_sauter_k(12.0, 0.8, 0.31, 256, seed=20260825)
    second = sample_sauter_k(12.0, 0.8, 0.31, 256, seed=20260825)
    third = sample_sauter_k(12.0, 0.8, 0.31, 256, seed=20260826)
    np.testing.assert_array_equal(first, second)
    assert not np.array_equal(first, third)
    np.testing.assert_allclose(np.linalg.norm(first, axis=1), 1.0, atol=3.0e-15)


def test_deterministic_sampler_is_reproducible_and_has_dipole_moment() -> None:
    polarization = 0.62
    psi = -0.33
    mu_a, phi_a = sample_sauter_mu_phi(
        0.0, polarization, psi, 30000, sampling="stratified"
    )
    mu_b, phi_b = sample_sauter_mu_phi(
        0.0, polarization, psi, 30000, sampling="deterministic"
    )
    np.testing.assert_array_equal(mu_a, mu_b)
    np.testing.assert_array_equal(phi_a, phi_b)
    observed = 2.0 * np.mean(np.cos(2.0 * (phi_a - psi)))
    assert observed == pytest.approx(polarization, abs=3.0e-4)


def test_reconstructed_azimuth_sampler_has_mu100_amplitude_and_phase() -> None:
    polarization = 0.76
    mu100 = 0.48
    psi = 0.57
    phi = sample_reconstructed_azimuths(
        polarization, psi, mu100, 50000, sampling="stratified"
    )
    harmonic = 2.0 * np.mean(np.exp(2.0j * phi))
    expected = polarization * mu100 * np.exp(2.0j * psi)
    assert harmonic == pytest.approx(expected, abs=2.0e-4)


def test_array_mu100_is_supported_and_seeded() -> None:
    mu100 = np.linspace(0.2, 0.6, 20)
    first = sample_reconstructed_azimuths(0.5, 0.2, mu100, 20, seed=4)
    second = sample_reconstructed_azimuths(0.5, 0.2, mu100, 20, seed=4)
    np.testing.assert_array_equal(first, second)


def test_rotation_maps_local_basis_and_roundtrips() -> None:
    photon = np.array([1.0, -2.0, 3.0])
    reference = np.array([0.7, 0.4, -0.2])
    basis = photon_frame(photon, reference)
    assert basis.T @ basis == pytest.approx(np.eye(3), abs=2.0e-15)
    assert np.linalg.det(basis) == pytest.approx(1.0, abs=2.0e-15)

    local_axes = np.eye(3)
    lab_axes = rotate_local_to_lab(local_axes, photon, reference)
    np.testing.assert_allclose(lab_axes, basis.T, atol=2.0e-15)
    np.testing.assert_allclose(
        rotate_lab_to_local(lab_axes, photon, reference), local_axes, atol=2.0e-15
    )


def test_rotation_handles_reference_parallel_to_photon() -> None:
    photon = np.array([0.2, -0.4, 0.7])
    reference = 5.0 * photon
    basis = photon_frame(photon, reference)
    np.testing.assert_allclose(basis.T @ basis, np.eye(3), atol=2.0e-15)
    assert np.linalg.det(basis) == pytest.approx(1.0, abs=2.0e-15)
    np.testing.assert_allclose(basis[:, 2], photon / np.linalg.norm(photon))


def test_frame_is_reference_scale_invariant_and_rejects_zero() -> None:
    photon = np.array((0.3, -0.2, 0.9))
    reference = np.array((0.4, 0.8, -0.1))
    np.testing.assert_allclose(
        photon_frame(photon, reference),
        photon_frame(photon, reference * 1.0e-18),
        atol=2.0e-15,
    )
    with pytest.raises(ValueError, match="transverse_reference"):
        photon_frame(photon, np.zeros(3))


def test_evpa_rotation_rotates_sample_harmonic() -> None:
    phi_zero = sample_reconstructed_azimuths(
        1.0, 0.0, 0.7, 30000, sampling="stratified"
    )
    delta = 0.41
    phi_rotated = sample_reconstructed_azimuths(
        1.0, delta, 0.7, 30000, sampling="stratified"
    )
    phase_zero = 0.5 * np.angle(np.mean(np.exp(2.0j * phi_zero)))
    phase_rotated = 0.5 * np.angle(np.mean(np.exp(2.0j * phi_rotated)))
    assert phase_zero == pytest.approx(0.0, abs=1.0e-4)
    assert phase_rotated - phase_zero == pytest.approx(delta, abs=1.0e-4)


def test_sampler_argument_validation() -> None:
    with pytest.raises(ValueError, match="either rng or seed"):
        sample_sauter_k(5.0, size=1, rng=np.random.default_rng(1), seed=1)
    with pytest.raises(ValueError, match="does not accept"):
        sample_sauter_k(5.0, size=1, seed=1, sampling="stratified")
    with pytest.raises(ValueError, match="mu100"):
        sample_reconstructed_azimuths(1.0, 0.0, 1.2, 3)
    with pytest.raises(ValueError, match="size"):
        sample_sauter_k(5.0, size=-1)


def test_gaussian_response_reproduces_declared_mu100() -> None:
    energy = 5.4569
    polarization = 0.72
    psi = 0.31
    mu100 = 0.48
    rng = np.random.default_rng(44)
    directions = sample_sauter_k(
        energy, polarization, psi, 160000, rng=rng
    )
    true_phi = np.arctan2(directions[:, 1], directions[:, 0])
    sigma = gaussian_angular_resolution_sigma(energy, mu100)
    reconstructed = smear_axial_azimuths(true_phi, sigma, rng)
    harmonic = 2.0 * np.mean(np.exp(2.0j * reconstructed))
    expected = polarization * mu100 * np.exp(2.0j * psi)
    assert harmonic == pytest.approx(expected, abs=5.0e-3)
    assert sauter_intrinsic_analyzing_power(energy) > mu100
