"""Reproducible samplers for microscopic and reconstructed azimuths."""

from __future__ import annotations

import math
import operator
from functools import lru_cache
from typing import Literal, TypeAlias

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .physics import (
    TWO_PI,
    reconstructed_azimuth_density,
    sauter_local_analyzing_power,
    sauter_polar_marginal,
)

SamplingMode: TypeAlias = Literal["random", "stratified", "deterministic"]


def _event_count(size: int) -> int:
    try:
        result = operator.index(size)
    except TypeError as error:
        raise TypeError("size must be an integer") from error
    if result < 0:
        raise ValueError("size must be non-negative")
    return result


def _rng_from_arguments(
    rng: np.random.Generator | None,
    seed: int | np.random.SeedSequence | None,
) -> np.random.Generator:
    if rng is not None and seed is not None:
        raise ValueError("pass either rng or seed, not both")
    if rng is not None:
        if not isinstance(rng, np.random.Generator):
            raise TypeError("rng must be a numpy.random.Generator")
        return rng
    return np.random.default_rng(seed)


def _unit_pairs(
    size: int,
    sampling: SamplingMode,
    rng: np.random.Generator | None,
    seed: int | np.random.SeedSequence | None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    if sampling == "random":
        generator = _rng_from_arguments(rng, seed)
        return generator.random(size), generator.random(size)
    if sampling not in ("stratified", "deterministic"):
        raise ValueError("sampling must be 'random', 'stratified', or 'deterministic'")
    if rng is not None or seed is not None:
        raise ValueError("deterministic/stratified sampling does not accept rng or seed")
    if size == 0:
        empty = np.empty(0, dtype=np.float64)
        return empty, empty.copy()

    # Centered polar strata plus an irrational lattice for azimuth avoid an
    # artificial one-to-one diagonal while remaining exactly reproducible.
    index = np.arange(size, dtype=np.float64) + 0.5
    unit_mu = index / size
    golden_conjugate = (math.sqrt(5.0) - 1.0) / 2.0
    unit_phi = np.mod(index * golden_conjugate, 1.0)
    return unit_mu, unit_phi


@lru_cache(maxsize=64)
def _cached_sauter_mu_cdf(
    kinetic_energy_keV: float, cdf_grid_size: int
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    if cdf_grid_size < 1025:
        raise ValueError("cdf_grid_size must be at least 1025")
    mu_grid = np.linspace(-1.0, 1.0, cdf_grid_size, dtype=np.float64)
    density = sauter_polar_marginal(mu_grid, kinetic_energy_keV)
    dmu = np.diff(mu_grid)
    areas = 0.5 * (density[:-1] + density[1:]) * dmu
    cdf = np.concatenate(([0.0], np.cumsum(areas, dtype=np.float64)))
    total = float(cdf[-1])
    if not math.isfinite(total) or total <= 0.0:
        raise RuntimeError("failed to construct the Sauter polar CDF")
    cdf /= total
    cdf[-1] = 1.0
    mu_grid.setflags(write=False)
    cdf.setflags(write=False)
    return mu_grid, cdf


def invert_cos2_azimuth_cdf(
    unit_samples: ArrayLike,
    amplitude: ArrayLike,
    evpa_rad: ArrayLike,
    *,
    iterations: int = 54,
) -> NDArray[np.float64]:
    """Invert ``[1+a cos(2(phi-psi))]/(2pi)`` on ``[0,2pi)``.

    Explicit uniform variates make this routine useful for both seeded random
    generation and deterministic artwork layouts.  Bisection remains robust at
    ``|a|=1``, where the conditional PDF touches zero.
    """

    unit = np.asarray(unit_samples, dtype=np.float64)
    amplitude_array = np.asarray(amplitude, dtype=np.float64)
    evpa_array = np.asarray(evpa_rad, dtype=np.float64)
    unit, amplitude_array, evpa_array = np.broadcast_arrays(
        unit, amplitude_array, evpa_array
    )
    if np.any(~np.isfinite(unit)) or np.any((unit < 0.0) | (unit >= 1.0)):
        raise ValueError("unit_samples must lie in [0, 1)")
    if np.any(~np.isfinite(amplitude_array)) or np.any(
        np.abs(amplitude_array) > 1.0 + 1.0e-12
    ):
        raise ValueError("azimuthal amplitude must lie in [-1, 1]")
    if np.any(~np.isfinite(evpa_array)):
        raise ValueError("evpa_rad must be finite")
    if iterations < 1:
        raise ValueError("iterations must be positive")
    amplitude_array = np.clip(amplitude_array, -1.0, 1.0)

    lower = np.zeros(unit.shape, dtype=np.float64)
    upper = np.full(unit.shape, TWO_PI, dtype=np.float64)
    sin_2psi = np.sin(2.0 * evpa_array)
    for _ in range(iterations):
        midpoint = 0.5 * (lower + upper)
        cdf = midpoint / TWO_PI + amplitude_array / (2.0 * TWO_PI) * (
            np.sin(2.0 * (midpoint - evpa_array)) + sin_2psi
        )
        below = cdf < unit
        lower = np.where(below, midpoint, lower)
        upper = np.where(below, upper, midpoint)
    return np.mod(0.5 * (lower + upper), TWO_PI)


def sample_sauter_mu_phi(
    kinetic_energy_keV: float,
    polarization: float = 1.0,
    evpa_rad: float = 0.0,
    size: int = 1,
    rng: np.random.Generator | None = None,
    *,
    seed: int | np.random.SeedSequence | None = None,
    sampling: SamplingMode = "random",
    cdf_grid_size: int = 32769,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Sample normalized Sauter K-shell ``(mu, phi)`` pairs.

    Use ``sampling='random'`` with either ``rng`` or ``seed`` for stochastic
    events.  ``sampling='stratified'`` (or ``'deterministic'``) returns a fixed
    low-discrepancy layout and accepts neither.
    """

    size = _event_count(size)
    polarization = float(polarization)
    evpa_rad = float(evpa_rad)
    if not math.isfinite(polarization) or not 0.0 <= polarization <= 1.0:
        raise ValueError("polarization must lie in [0, 1]")
    if not math.isfinite(evpa_rad):
        raise ValueError("evpa_rad must be finite")

    unit_mu, unit_phi = _unit_pairs(size, sampling, rng, seed)
    mu_grid, cdf = _cached_sauter_mu_cdf(
        float(kinetic_energy_keV), operator.index(cdf_grid_size)
    )
    mu = np.interp(unit_mu, cdf, mu_grid)
    amplitude = polarization * sauter_local_analyzing_power(
        mu, kinetic_energy_keV
    )
    phi = invert_cos2_azimuth_cdf(unit_phi, amplitude, evpa_rad)
    return mu, phi


def sample_sauter_k(
    kinetic_energy_keV: float,
    polarization: float = 1.0,
    evpa_rad: float = 0.0,
    size: int = 1,
    rng: np.random.Generator | None = None,
    *,
    seed: int | np.random.SeedSequence | None = None,
    sampling: SamplingMode = "random",
    cdf_grid_size: int = 32769,
) -> NDArray[np.float64]:
    """Return Sauter-sampled local photoelectron directions of shape ``(N,3)``."""

    mu, phi = sample_sauter_mu_phi(
        kinetic_energy_keV,
        polarization=polarization,
        evpa_rad=evpa_rad,
        size=size,
        rng=rng,
        seed=seed,
        sampling=sampling,
        cdf_grid_size=cdf_grid_size,
    )
    sin_theta = np.sqrt(np.maximum(0.0, 1.0 - mu * mu))
    return np.column_stack(
        (sin_theta * np.cos(phi), sin_theta * np.sin(phi), mu)
    )


def sample_reconstructed_azimuths(
    polarization: float,
    evpa_rad: float,
    mu100: ArrayLike,
    size: int,
    rng: np.random.Generator | None = None,
    *,
    seed: int | np.random.SeedSequence | None = None,
    sampling: SamplingMode = "random",
) -> NDArray[np.float64]:
    """Sample detector-level reconstructed azimuths with modulation ``mu100``.

    This samples ``[1 + mu100 P_L cos(2(phi-EVPA))]/(2pi)`` and must not be
    used in place of ``sample_sauter_k`` for initial electron directions.
    ``mu100`` may be a scalar or an array broadcastable to ``(size,)``.
    """

    size = _event_count(size)
    polarization = float(polarization)
    evpa_rad = float(evpa_rad)
    if not math.isfinite(polarization) or not 0.0 <= polarization <= 1.0:
        raise ValueError("polarization must lie in [0, 1]")
    if not math.isfinite(evpa_rad):
        raise ValueError("evpa_rad must be finite")

    mu100_array = np.asarray(mu100, dtype=np.float64)
    if np.any(~np.isfinite(mu100_array)) or np.any(
        (mu100_array < 0.0) | (mu100_array > 1.0)
    ):
        raise ValueError("mu100 must lie in [0, 1]")
    try:
        modulation = np.broadcast_to(mu100_array, (size,))
    except ValueError as error:
        raise ValueError("mu100 must be scalar or broadcastable to (size,)") from error

    _, unit_phi = _unit_pairs(size, sampling, rng, seed)
    return invert_cos2_azimuth_cdf(
        unit_phi, polarization * modulation, evpa_rad
    )


__all__ = [
    "SamplingMode",
    "invert_cos2_azimuth_cdf",
    "reconstructed_azimuth_density",
    "sample_reconstructed_azimuths",
    "sample_sauter_k",
    "sample_sauter_mu_phi",
]
