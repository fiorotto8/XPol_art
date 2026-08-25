"""Explicit illustrative detector-response mappings.

These helpers are not microscopic cross sections and are intentionally kept
outside :mod:`xpol_art.physics`.  They provide a controlled angular-resolution
model for artwork that must pair a true sampled track with a reconstructed
azimuth while reproducing a declared detector modulation factor.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .physics import sauter_local_analyzing_power, sauter_polar_marginal


def sauter_intrinsic_analyzing_power(
    kinetic_energy_keV: float,
    *,
    quadrature_order: int = 240,
) -> float:
    """Return the Sauter analyzing power after integrating over polar angle."""
    if quadrature_order < 32:
        raise ValueError("quadrature_order must be at least 32")
    mu, weights = np.polynomial.legendre.leggauss(quadrature_order)
    marginal = sauter_polar_marginal(mu, kinetic_energy_keV)
    local = sauter_local_analyzing_power(mu, kinetic_energy_keV)
    result = float(np.sum(weights * marginal * local))
    if result < -1.0e-12 or result > 1.0 + 1.0e-12:
        raise RuntimeError("integrated Sauter analyzing power left its physical range")
    return float(np.clip(result, -1.0, 1.0))


def gaussian_angular_resolution_sigma(
    kinetic_energy_keV: float,
    mu100: float,
) -> float:
    """Gaussian azimuthal width yielding a requested reconstructed ``mu100``.

    If ``delta ~ Normal(0, sigma^2)``, the second harmonic is attenuated by
    ``exp(-2 sigma^2)``.  Combining this with the intrinsic Sauter analyzing
    power gives ``exp(-2 sigma^2) = mu100 / Abar_S``.
    """
    mu100 = float(mu100)
    if not math.isfinite(mu100) or mu100 <= 0.0 or mu100 > 1.0:
        raise ValueError("mu100 must lie in (0, 1]")
    intrinsic = sauter_intrinsic_analyzing_power(kinetic_energy_keV)
    if mu100 > intrinsic + 1.0e-12:
        raise ValueError("mu100 cannot exceed the intrinsic Sauter analyzing power")
    return math.sqrt(-0.5 * math.log(mu100 / intrinsic))


def smear_axial_azimuths(
    true_phi: ArrayLike,
    sigma_rad: float,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    """Smear true azimuths and wrap them to ``[0, 2pi)``.

    The response is an illustrative angular-resolution model.  It does not
    attempt to replace electron transport or a detector-specific calibration.
    """
    phi = np.asarray(true_phi, dtype=np.float64)
    sigma_rad = float(sigma_rad)
    if np.any(~np.isfinite(phi)):
        raise ValueError("true_phi must be finite")
    if not isinstance(rng, np.random.Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    if not math.isfinite(sigma_rad) or sigma_rad < 0.0:
        raise ValueError("sigma_rad must be finite and non-negative")
    return np.mod(phi + rng.normal(0.0, sigma_rad, size=phi.shape), 2.0 * math.pi)


__all__ = [
    "gaussian_angular_resolution_sigma",
    "sauter_intrinsic_analyzing_power",
    "smear_axial_azimuths",
]
