"""The angular distribution, its samples and the simulated detector."""
import math

import numpy as np
import pytest

from visualization import events
from visualization.physics import photoelectron_kinetic_energy, sample_sauter, sauter_density, sauter_polar_density

MU, WEIGHT = np.polynomial.legendre.leggauss(240)
PHI = (np.arange(360) + 0.5) * math.tau / 360


@pytest.mark.parametrize("kinetic", [0.0, 1.0, 10.0, 100.0])
def test_density_is_normalized_and_peaks_along_the_electric_field(kinetic):
    density = sauter_density(MU[:, None], PHI, kinetic, 0.413)
    over_phi = density.sum(1) * math.tau / 360
    np.testing.assert_allclose(over_phi, sauter_polar_density(MU, kinetic), rtol=1e-12)
    assert (WEIGHT * over_phi).sum() == pytest.approx(1.0, abs=3e-13)
    assert sauter_density(0.15, 0.413, kinetic, 0.413) > 50 * sauter_density(0.15, 0.413 + math.pi / 2, kinetic, 0.413)


def test_slow_electrons_follow_the_dipole_law_and_fast_ones_lean_forward():
    dipole = 3 / (4 * math.pi) * (1 - MU[:, None] ** 2) * np.cos(PHI - 0.29) ** 2
    np.testing.assert_allclose(sauter_density(MU[:, None], PHI, 0.0, 0.29), dipole, atol=3e-16)
    lean = [(WEIGHT * MU * sauter_polar_density(MU, kinetic)).sum() for kinetic in (0.0, 10.0, 100.0)]
    assert abs(lean[0]) < 1e-14 and lean[0] < lean[1] < lean[2]


def test_samples_follow_the_density():
    d = sample_sauter(50.0, 0.31, 200_000, np.random.default_rng(1))
    np.testing.assert_allclose(np.linalg.norm(d, axis=1), 1.0, atol=1e-14)
    assert d[:, 2].mean() == pytest.approx((WEIGHT * MU * sauter_polar_density(MU, 50.0)).sum(), abs=0.005)
    expected = (WEIGHT[:, None] * sauter_density(MU[:, None], PHI, 50.0, 0.31) * np.exp(2j * PHI)).sum() * math.tau / 360
    assert np.exp(2j * np.arctan2(d[:, 1], d[:, 0])).mean() == pytest.approx(expected, abs=0.005)
    with pytest.raises(ValueError):
        photoelectron_kinetic_energy(0.5)


def test_simulation_conserves_energy_and_recovers_the_polarization_angle():
    events.self_check()


def test_every_point_falls_in_its_nearest_hexagonal_pixel():
    xy = np.random.default_rng(1).uniform(-1, 1, (4000, 2))
    q, r = np.meshgrid(np.arange(-60, 61), np.arange(-60, 61))
    lattice = np.stack([events.PITCH * (q + r / 2), events.PITCH * math.sqrt(3) / 2 * r], -1).reshape(-1, 2)
    best = np.array([np.hypot(*(lattice - p).T).min() for p in xy])
    np.testing.assert_allclose(np.hypot(*(xy - events.pixel(xy)).T), best, atol=1e-12)


def test_reconstruction_starts_at_the_faint_end():
    x, charge = np.linspace(0, 0.5, 11), np.linspace(1, 6, 11)       # denser towards the end, like a stopping electron
    phi, start = events.reconstruct(np.column_stack([x * math.cos(0.4), x * math.sin(0.4)]), charge)
    assert abs((phi - 0.4 + np.pi / 2) % np.pi - np.pi / 2) < 1e-6
    assert np.hypot(*start) < 0.2


def test_cloud_is_evenly_filled_so_dense_means_likely():
    for kev in (6.0, 50.0):
        direction, radius = events.probability_cloud(20_000, kev, 0.0)
        phi = np.arctan2(-direction[:, 1], direction[:, 0])
        peak = sauter_density(np.linspace(-1, 1, 4001), 0.0, photoelectron_kinetic_energy(6.0)).max()
        surface = sauter_density(-direction[:, 2], phi, photoelectron_kinetic_energy(kev)) / peak
        fill = np.sort(radius**3 / surface)
        assert np.abs(fill - (np.arange(20_000) + 0.5) / 20_000).max() < 0.015


def test_each_electron_keeps_its_place_as_the_energy_rises():
    a, b = (events.probability_cloud(3000, kev, 0.0)[0] for kev in (20.0, 22.0))
    assert np.degrees(np.arccos((a * b).sum(1).clip(-1, 1))).max() < 5
