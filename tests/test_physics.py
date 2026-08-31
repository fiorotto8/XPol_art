from __future__ import annotations

import math

import numpy as np
import pytest

from xpol_art import (
    electron_speed_beta,
    polarization_to_stokes,
    reconstructed_azimuth_density,
    rotate_stokes_passive,
    sauter_density,
    sauter_intrinsic_analyzing_power,
    sauter_local_analyzing_power,
    sauter_modal_polar_angle,
    sauter_polar_marginal,
    sauter_w0,
    sauter_w1,
    stokes_to_polarization,
)


def _integrate_density(
    kinetic_energy_keV: float,
    polarization: float,
    evpa_rad: float,
) -> float:
    mu, weights = np.polynomial.legendre.leggauss(240)
    phi = (np.arange(360) + 0.5) * 2.0 * math.pi / 360
    density = sauter_density(
        mu[:, None],
        phi[None, :],
        kinetic_energy_keV,
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    return float(np.sum(weights[:, None] * density) * 2.0 * math.pi / 360)


@pytest.mark.parametrize("kinetic_energy_keV", [0.0, 1.0, 10.0, 100.0])
@pytest.mark.parametrize("polarization", [0.0, 0.37, 1.0])
def test_sauter_density_is_normalized_in_dmu_dphi(
    kinetic_energy_keV: float, polarization: float
) -> None:
    integral = _integrate_density(kinetic_energy_keV, polarization, 0.413)
    assert integral == pytest.approx(1.0, abs=3.0e-13)


def test_w0_w1_and_mixture_are_consistent() -> None:
    mu = np.linspace(-0.95, 0.95, 31)[:, None]
    phi = np.linspace(0.0, 2.0 * math.pi, 43, endpoint=False)[None, :]
    fraction = 0.42
    w0 = sauter_w0(mu, 50.0)
    w1 = sauter_w1(mu, phi, 50.0, evpa_rad=-0.23)
    mixed = sauter_density(
        mu, phi, 50.0, polarization=fraction, evpa_rad=-0.23
    )
    np.testing.assert_allclose(mixed, (1.0 - fraction) * w0 + fraction * w1)


def test_zero_energy_limit_is_exact_dipole_law() -> None:
    mu = np.linspace(-1.0, 1.0, 27)[:, None]
    phi = np.linspace(0.0, 2.0 * math.pi, 35, endpoint=False)[None, :]
    psi = 0.29
    expected_w0 = 3.0 / (8.0 * math.pi) * (1.0 - mu * mu)
    expected_w1 = (
        3.0
        / (4.0 * math.pi)
        * (1.0 - mu * mu)
        * np.cos(phi - psi) ** 2
    )
    np.testing.assert_allclose(sauter_w0(mu, 0.0), expected_w0, atol=2.0e-16)
    np.testing.assert_allclose(
        sauter_w1(mu, phi, 0.0, evpa_rad=psi), expected_w1, atol=3.0e-16
    )
    np.testing.assert_allclose(sauter_local_analyzing_power(mu, 0.0), 1.0)


def test_photoelectric_maximum_is_parallel_to_evpa() -> None:
    psi = 0.67
    for energy in (0.0, 10.0, 100.0):
        parallel = float(sauter_density(0.15, psi, energy, 1.0, psi))
        perpendicular = float(
            sauter_density(0.15, psi + math.pi / 2.0, energy, 1.0, psi)
        )
        assert parallel > perpendicular
    assert float(sauter_density(0.15, psi + math.pi / 2.0, 0.0, 1.0, psi)) < 1e-30


def test_relativistic_forward_focusing_increases_with_energy() -> None:
    mu, weights = np.polynomial.legendre.leggauss(300)
    mean_mu = []
    forward_probability = []
    for energy in (0.0, 10.0, 100.0):
        marginal = sauter_polar_marginal(mu, energy)
        mean_mu.append(float(np.sum(weights * mu * marginal)))
        forward_probability.append(float(np.sum(weights[mu > 0] * marginal[mu > 0])))
    assert mean_mu[0] == pytest.approx(0.0, abs=2.0e-15)
    assert mean_mu[2] > mean_mu[1] > mean_mu[0]
    assert forward_probability[2] > forward_probability[1] > 0.5


@pytest.mark.parametrize(
    ("kinetic_energy_keV", "expected_beta"),
    [
        (1.0, 0.06247),
        (5.0, 0.13887),
        (10.0, 0.19499),
        (30.0, 0.32838),
        (50.0, 0.41269),
        (100.0, 0.54822),
    ],
)
def test_electron_speed_reference_values(
    kinetic_energy_keV: float, expected_beta: float
) -> None:
    assert electron_speed_beta(kinetic_energy_keV) == pytest.approx(
        expected_beta, abs=5.0e-5
    )


@pytest.mark.parametrize(
    ("kinetic_energy_keV", "expected_power"),
    [
        (5.0, 0.99995),
        (10.0, 0.99981),
        (30.0, 0.99829),
        (50.0, 0.99528),
        (100.0, 0.98158),
    ],
)
def test_integrated_analyzing_power_reference_values(
    kinetic_energy_keV: float, expected_power: float
) -> None:
    assert sauter_intrinsic_analyzing_power(kinetic_energy_keV) == pytest.approx(
        expected_power, abs=2.0e-4
    )


def test_sauter_modal_angle_moves_forward_with_energy() -> None:
    angles = [sauter_modal_polar_angle(energy) for energy in (0.0, 9.4569, 79.4569)]
    assert angles[0] == pytest.approx(math.pi / 2.0, abs=1.0e-10)
    assert angles[2] < angles[1] < angles[0]
    assert math.degrees(angles[1]) == pytest.approx(69.13, abs=0.03)


def test_low_energy_intrinsic_azimuth_moment() -> None:
    polarization = 0.64
    psi = -0.38
    mu, mu_weights = np.polynomial.legendre.leggauss(180)
    phi = (np.arange(720) + 0.5) * 2.0 * math.pi / 720
    density = sauter_density(
        mu[:, None], phi[None, :], 0.0, polarization, psi
    )
    moment = np.sum(
        mu_weights[:, None]
        * density
        * np.cos(2.0 * (phi[None, :] - psi))
    ) * 2.0 * math.pi / 720
    assert 2.0 * moment == pytest.approx(polarization, abs=3.0e-14)


def test_reconstructed_density_is_normalized_with_expected_phase() -> None:
    phi = (np.arange(2048) + 0.5) * 2.0 * math.pi / 2048
    polarization = 0.71
    mu100 = 0.43
    psi = 0.37
    density = reconstructed_azimuth_density(phi, polarization, psi, mu100)
    step = 2.0 * math.pi / phi.size
    assert np.sum(density) * step == pytest.approx(1.0, abs=2.0e-15)
    complex_moment = np.sum(density * np.exp(2.0j * phi)) * step
    expected = 0.5 * polarization * mu100 * np.exp(2.0j * psi)
    assert complex_moment == pytest.approx(expected, abs=2.0e-15)


def test_stokes_roundtrip_and_passive_rotation() -> None:
    polarization, psi = 0.73, 0.41
    q, u = polarization_to_stokes(polarization, psi)
    recovered_p, recovered_psi = stokes_to_polarization(q, u)
    assert recovered_p == pytest.approx(polarization)
    assert recovered_psi == pytest.approx(psi)

    chi = -0.26
    q_rotated, u_rotated = rotate_stokes_passive(q, u, chi)
    _, rotated_psi = stokes_to_polarization(q_rotated, u_rotated)
    assert rotated_psi == pytest.approx(psi - chi)


@pytest.mark.parametrize(
    "call",
    [
        lambda: sauter_w0(1.01, 5.0),
        lambda: sauter_w0(0.0, -1.0),
        lambda: sauter_density(0.0, 0.0, 5.0, 1.01),
        lambda: stokes_to_polarization(1.0, 1.0),
        lambda: reconstructed_azimuth_density(0.0, 1.0, 0.0, 1.1),
    ],
)
def test_unphysical_inputs_are_rejected(call) -> None:
    with pytest.raises(ValueError):
        call()
