"""Validated analytic physics for photoelectric X-ray polarimetry.

This module contains only normalized angular densities.  It deliberately does
not contain detector response or rendering code.  Angles use the photon-local
right-handed frame from ``CrossSectionDescription.md``: the photon travels
along +z and an EVPA of zero lies along +x.  All densities are with respect to
``dmu dphi``, where ``mu = cos(theta)``.
"""

from __future__ import annotations

import math
from typing import TypeAlias

import numpy as np
from numpy.typing import ArrayLike, NDArray

ME_C2_KEV = 510.99895069
TWO_PI = 2.0 * math.pi

FloatArray: TypeAlias = NDArray[np.float64]


def _finite_nonnegative(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"{name} must be finite and non-negative")
    return value


def _polarization_fraction(value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        raise ValueError("polarization must lie in [0, 1]")
    return value


def _finite_angle(value: float, name: str = "evpa_rad") -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _validated_mu(mu: ArrayLike) -> FloatArray:
    result = np.asarray(mu, dtype=np.float64)
    if np.any(~np.isfinite(result)) or np.any((result < -1.0) | (result > 1.0)):
        raise ValueError("mu must be finite and lie in [-1, 1]")
    return result


def electron_lorentz_factors(kinetic_energy_keV: float) -> tuple[float, float]:
    """Return ``(gamma, beta=v/c)`` computed from photoelectron kinetic energy.

    The incident photon energy must not be substituted here.  For a selected
    shell, callers should first form ``T_e = E_gamma - binding_energy``.
    """

    kinetic_energy_keV = _finite_nonnegative(
        kinetic_energy_keV, "kinetic_energy_keV"
    )
    gamma = 1.0 + kinetic_energy_keV / ME_C2_KEV
    beta_squared = max(0.0, 1.0 - gamma**-2)
    return gamma, math.sqrt(beta_squared)


def electron_speed_beta(kinetic_energy_keV: float) -> float:
    """Return the photoelectron speed ``v/c`` from its kinetic energy."""

    return electron_lorentz_factors(kinetic_energy_keV)[1]


def polarization_to_stokes(
    polarization: float, evpa_rad: float
) -> tuple[float, float]:
    """Convert linear-polarization fraction and EVPA to normalized ``(q, u)``."""

    polarization = _polarization_fraction(polarization)
    evpa_rad = _finite_angle(evpa_rad)
    return (
        polarization * math.cos(2.0 * evpa_rad),
        polarization * math.sin(2.0 * evpa_rad),
    )


def stokes_to_polarization(q: float, u: float) -> tuple[float, float]:
    """Convert normalized linear Stokes parameters to ``(P_L, EVPA)``."""

    q = float(q)
    u = float(u)
    if not math.isfinite(q) or not math.isfinite(u):
        raise ValueError("q and u must be finite")
    polarization = math.hypot(q, u)
    if polarization > 1.0 + 1.0e-12:
        raise ValueError(
            f"unphysical normalized Stokes vector: q^2+u^2={polarization**2}"
        )
    polarization = min(polarization, 1.0)
    evpa_rad = 0.5 * math.atan2(u, q) if polarization > 0.0 else 0.0
    return polarization, evpa_rad


def rotate_stokes_passive(q: float, u: float, axis_rotation_rad: float) -> tuple[float, float]:
    """Rotate normalized Stokes parameters under a passive basis rotation.

    If the transverse coordinate axes rotate by ``chi``, this returns
    ``q' = q cos(2 chi) + u sin(2 chi)`` and
    ``u' = -q sin(2 chi) + u cos(2 chi)``.
    """

    polarization, _ = stokes_to_polarization(q, u)
    del polarization  # validation is the purpose of this conversion
    axis_rotation_rad = _finite_angle(axis_rotation_rad, "axis_rotation_rad")
    cosine = math.cos(2.0 * axis_rotation_rad)
    sine = math.sin(2.0 * axis_rotation_rad)
    return q * cosine + u * sine, -q * sine + u * cosine


def _atanh_over_x(x: float) -> float:
    """Evaluate atanh(x)/x stably around zero for ``0 <= x < 1``."""

    if x == 0.0:
        return 1.0
    if x < 1.0e-5:
        x2 = x * x
        return 1.0 + x2 / 3.0 + x2 * x2 / 5.0 + x2 * x2 * x2 / 7.0
    return math.atanh(x) / x


def sauter_normalization(kinetic_energy_keV: float) -> float:
    """Return the analytic Sauter K-shell normalization ``N(gamma)``."""

    gamma, beta = electron_lorentz_factors(kinetic_energy_keV)
    ratio = _atanh_over_x(beta) / gamma**2
    return 1.0 + (
        0.75
        * gamma
        * (gamma - 2.0)
        / (gamma + 1.0)
        * (1.0 - ratio)
    )


def sauter_w0(mu: ArrayLike, kinetic_energy_keV: float) -> FloatArray:
    """Normalized unpolarized Sauter density ``W0(mu)`` per ``dmu dphi``."""

    mu_array = _validated_mu(mu)
    gamma, beta = electron_lorentz_factors(kinetic_energy_keV)
    chi = 1.0 - beta * mu_array
    normalization = sauter_normalization(kinetic_energy_keV)
    correction = 1.0 + (
        0.5
        * gamma
        * (gamma - 1.0)
        * (gamma - 2.0)
        * chi
    )
    return (
        3.0
        / (8.0 * math.pi * gamma**4 * normalization)
        * (1.0 - mu_array * mu_array)
        / chi**4
        * correction
    )


def sauter_polar_marginal(mu: ArrayLike, kinetic_energy_keV: float) -> FloatArray:
    """Normalized polar marginal ``p(mu) = integral W dphi = 2 pi W0``."""

    return TWO_PI * sauter_w0(mu, kinetic_energy_keV)


def sauter_local_analyzing_power(
    mu: ArrayLike, kinetic_energy_keV: float
) -> FloatArray:
    """Return the local Sauter analyzing power ``A_S(mu)``.

    It enters the conditional density as
    ``[1 + P_L A_S cos(2(phi-EVPA))] / (2 pi)``.
    """

    mu_array = _validated_mu(mu)
    gamma, beta = electron_lorentz_factors(kinetic_energy_keV)
    chi = 1.0 - beta * mu_array
    h_term = 1.0 - 0.5 * gamma * (gamma - 1.0) * chi
    c_term = 0.25 * gamma * (gamma - 1.0) ** 2 * chi
    analyzing_power = h_term / (h_term + 2.0 * c_term)
    if np.any(np.abs(analyzing_power) > 1.0 + 1.0e-10):
        raise RuntimeError("Sauter analyzing power left its physical range")
    return np.clip(analyzing_power, -1.0, 1.0)


def sauter_w1(
    mu: ArrayLike,
    phi: ArrayLike,
    kinetic_energy_keV: float,
    evpa_rad: float = 0.0,
) -> FloatArray:
    """Normalized fully linearly polarized Sauter density ``W1``.

    The distribution is maximal parallel to ``evpa_rad``.  Relativistic Sauter
    terms leave a small, physical nonzero density perpendicular to the EVPA.
    """

    mu_array = _validated_mu(mu)
    phi_array = np.asarray(phi, dtype=np.float64)
    if np.any(~np.isfinite(phi_array)):
        raise ValueError("phi must be finite")
    evpa_rad = _finite_angle(evpa_rad)
    mu_array, phi_array = np.broadcast_arrays(mu_array, phi_array)

    gamma, beta = electron_lorentz_factors(kinetic_energy_keV)
    chi = 1.0 - beta * mu_array
    normalization = sauter_normalization(kinetic_energy_keV)
    h_term = 1.0 - 0.5 * gamma * (gamma - 1.0) * chi
    c_term = 0.25 * gamma * (gamma - 1.0) ** 2 * chi
    braces = np.cos(phi_array - evpa_rad) ** 2 * h_term + c_term
    return (
        3.0
        / (4.0 * math.pi * gamma**4 * normalization)
        * (1.0 - mu_array * mu_array)
        / chi**4
        * braces
    )


def sauter_density(
    mu: ArrayLike,
    phi: ArrayLike,
    kinetic_energy_keV: float,
    polarization: float = 1.0,
    evpa_rad: float = 0.0,
) -> FloatArray:
    """Return the normalized partially polarized Sauter K-shell density.

    This is exactly ``(1-P_L) W0 + P_L W1`` and is normalized over
    ``mu in [-1,1]`` and ``phi in [0,2pi)``.  The kinetic-energy argument is
    the photoelectron energy, not the incident photon energy.
    """

    polarization = _polarization_fraction(polarization)
    evpa_rad = _finite_angle(evpa_rad)
    mu_array = _validated_mu(mu)
    phi_array = np.asarray(phi, dtype=np.float64)
    if np.any(~np.isfinite(phi_array)):
        raise ValueError("phi must be finite")
    mu_array, phi_array = np.broadcast_arrays(mu_array, phi_array)

    unpolarized = sauter_w0(mu_array, kinetic_energy_keV)
    if polarization == 0.0:
        return unpolarized
    fully_polarized = sauter_w1(
        mu_array, phi_array, kinetic_energy_keV, evpa_rad=evpa_rad
    )
    return (1.0 - polarization) * unpolarized + polarization * fully_polarized


def sauter_modal_polar_angle(
    kinetic_energy_keV: float,
    polarization: float = 1.0,
    evpa_rad: float = 0.0,
) -> float:
    """Return the polar angle of the Sauter density maximum, in radians.

    The maximum is evaluated in the EVPA plane, where photoelectric emission
    is strongest.  This is a descriptive statistic of the full distribution,
    not an event-by-event energy estimator.  A dense angular bracket followed
    by a local parabolic interpolation keeps the result deterministic without
    introducing a rendering dependency into the physics package.
    """

    kinetic_energy_keV = _finite_nonnegative(
        kinetic_energy_keV, "kinetic_energy_keV"
    )
    polarization = _polarization_fraction(polarization)
    evpa_rad = _finite_angle(evpa_rad)
    theta = np.linspace(0.0, math.pi, 8193, dtype=np.float64)
    density = sauter_density(
        np.cos(theta),
        np.full_like(theta, evpa_rad),
        kinetic_energy_keV,
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    index = int(np.argmax(density))
    if index == 0 or index == theta.size - 1:
        return float(theta[index])

    left, peak, right = map(float, density[index - 1 : index + 2])
    curvature = left - 2.0 * peak + right
    offset = 0.0 if curvature == 0.0 else 0.5 * (left - right) / curvature
    offset = float(np.clip(offset, -1.0, 1.0))
    return float(theta[index] + offset * (theta[1] - theta[0]))


def reconstructed_azimuth_density(
    phi: ArrayLike,
    polarization: float,
    evpa_rad: float,
    mu100: ArrayLike,
) -> FloatArray:
    """Detector-level reconstructed-azimuth density per radian.

    ``mu100`` is the detector modulation factor for a 100% polarized beam.  It
    is intentionally kept separate from the microscopic Sauter kernel.
    """

    polarization = _polarization_fraction(polarization)
    evpa_rad = _finite_angle(evpa_rad)
    phi_array = np.asarray(phi, dtype=np.float64)
    mu100_array = np.asarray(mu100, dtype=np.float64)
    if np.any(~np.isfinite(phi_array)):
        raise ValueError("phi must be finite")
    if np.any(~np.isfinite(mu100_array)) or np.any(
        (mu100_array < 0.0) | (mu100_array > 1.0)
    ):
        raise ValueError("mu100 must lie in [0, 1]")
    return (
        1.0
        + polarization
        * mu100_array
        * np.cos(2.0 * (phi_array - evpa_rad))
    ) / TWO_PI


__all__ = [
    "ME_C2_KEV",
    "TWO_PI",
    "electron_lorentz_factors",
    "electron_speed_beta",
    "polarization_to_stokes",
    "reconstructed_azimuth_density",
    "rotate_stokes_passive",
    "sauter_density",
    "sauter_local_analyzing_power",
    "sauter_modal_polar_angle",
    "sauter_normalization",
    "sauter_polar_marginal",
    "sauter_w0",
    "sauter_w1",
    "stokes_to_polarization",
]
