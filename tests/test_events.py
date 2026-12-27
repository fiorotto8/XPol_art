"""The simulated events behind the shots."""

from __future__ import annotations

import math

import numpy as np

from visualization import events
from xpol_art import sauter_density


def test_simulation_conserves_energy_and_recovers_the_polarization_angle() -> None:
    events.self_check()


def test_every_point_falls_in_its_nearest_hexagonal_pixel() -> None:
    xy = np.random.default_rng(1).uniform(-1, 1, (4000, 2))
    centre = events.pixel(xy)
    r = np.arange(-60, 61)
    q, r = np.meshgrid(r, r)
    lattice = np.stack([events.PITCH * (q + r / 2), events.PITCH * math.sqrt(3) / 2 * r], -1).reshape(-1, 2)
    best = np.array([np.hypot(*(lattice - p).T).min() for p in xy])
    np.testing.assert_allclose(np.hypot(*(xy - centre).T), best, atol=1e-12)


def test_reconstruction_starts_at_the_faint_end() -> None:
    x = np.linspace(0, 0.5, 11)
    charge = np.linspace(1, 6, 11)                       # denser towards the end, like a stopping electron
    phi, start = events.reconstruct(np.column_stack([x * math.cos(0.4), x * math.sin(0.4)]), charge)
    assert abs((phi - 0.4 + np.pi / 2) % np.pi - np.pi / 2) < 1e-6
    assert np.hypot(*start) < 0.2


def test_cloud_is_uniform_inside_the_probability_surface() -> None:
    """r^3 / r_max^3 is uniform, so dense means likely; the cloud leans forward (down) with energy."""
    lean = []
    for kev in (6.0, 50.0):
        direction, radius = events.probability_cloud(20000, kev, 0.0)
        mu, phi = -direction[:, 2], np.arctan2(-direction[:, 1], direction[:, 0])
        slow = sauter_density(np.linspace(-1, 1, 4001), np.zeros(4001), 6.0 - 0.5431, 1.0, 0.0).max()
        fill = radius**3 / (sauter_density(mu.clip(-1, 1), phi, kev - 0.5431, 1.0, 0.0) / slow)
        np.testing.assert_allclose(np.histogram(fill, 10, (0, 1))[0] / 20000, 0.1, atol=0.012)
        lean.append(mu.mean())
    assert 0 < lean[0] < lean[1]


def test_same_electrons_at_every_energy() -> None:
    """Shot 2 morphs one cloud: neighbouring energies must move each electron only a little."""
    a, b = (events.probability_cloud(3000, kev, 0.0)[0] for kev in (20.0, 22.0))
    assert np.degrees(np.arccos((a * b).sum(1).clip(-1, 1))).max() < 5
