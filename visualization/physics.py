"""Where a photoelectron goes: the normalized Sauter distribution of a K shell, and random samples of it.

Photon frame: the X-ray travels along +z and an electric-vector angle (EVPA) of zero lies along +x.
Densities are per dmu dphi with mu = cos(theta), for fully polarized X-rays. `kinetic` is the energy
of the electron in keV, not of the photon. CrossSectionDescription.md derives the formulas.
"""
import math

import numpy as np

ELECTRON_MASS_KEV = 510.99895069
OXYGEN_K_BINDING_KEV = 0.5431


def photoelectron_kinetic_energy(photon_kev, binding_kev=OXYGEN_K_BINDING_KEV):
    if photon_kev <= binding_kev:
        raise ValueError("the photon energy must lie above the shell edge")
    return photon_kev - binding_kev


def _terms(mu, kinetic):
    """gamma, 1 - beta mu, and the factor shared by both densities."""
    gamma = 1.0 + kinetic / ELECTRON_MASS_KEV
    beta = math.sqrt(1.0 - gamma**-2)
    ratio = (math.atanh(beta) / beta if beta else 1.0) / gamma**2
    norm = 1.0 + 0.75 * gamma * (gamma - 2.0) / (gamma + 1.0) * (1.0 - ratio)
    chi = 1.0 - beta * mu
    return gamma, chi, (1.0 - mu * mu) / chi**4 / (gamma**4 * norm)


def sauter_polar_density(mu, kinetic):
    """Density of mu alone; it does not depend on the polarization."""
    gamma, chi, common = _terms(mu, kinetic)
    return 0.75 * common * (1.0 + 0.5 * gamma * (gamma - 1.0) * (gamma - 2.0) * chi)


def _azimuth_terms(gamma, chi):
    """The azimuth follows h cos^2(phi - evpa) + c."""
    return 1.0 - 0.5 * gamma * (gamma - 1.0) * chi, 0.25 * gamma * (gamma - 1.0) ** 2 * chi


def sauter_density(mu, phi, kinetic, evpa=0.0):
    gamma, chi, common = _terms(mu, kinetic)
    h, c = _azimuth_terms(gamma, chi)
    return 3.0 / (4.0 * math.pi) * common * (np.cos(phi - evpa) ** 2 * h + c)


def sample_sauter(kinetic, evpa, size, rng):
    """Unit vectors of `size` electrons: mu from its tabulated cumulative curve, then phi by bisection."""
    unit_mu, unit_phi = rng.random(size), rng.random(size)
    grid = np.linspace(-1.0, 1.0, 32769)
    density = sauter_polar_density(grid, kinetic)
    cumulative = np.concatenate(([0.0], np.cumsum(0.5 * (density[:-1] + density[1:]) * np.diff(grid))))
    mu = np.interp(unit_mu, cumulative / cumulative[-1], grid)

    gamma, chi, _ = _terms(mu, kinetic)
    h, c = _azimuth_terms(gamma, chi)
    amplitude = h / (h + 2.0 * c)                        # phi follows 1 + amplitude cos(2 (phi - evpa))
    low, high = np.zeros(size), np.full(size, math.tau)
    for _ in range(54):
        phi = 0.5 * (low + high)
        below = phi + amplitude / 2.0 * (np.sin(2.0 * (phi - evpa)) + math.sin(2.0 * evpa)) < unit_phi * math.tau
        low, high = np.where(below, phi, low), np.where(below, high, phi)
    phi, sine = 0.5 * (low + high), np.sqrt(1.0 - mu * mu)
    return np.column_stack((sine * np.cos(phi), sine * np.sin(phi), mu))
