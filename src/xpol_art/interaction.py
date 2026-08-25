"""Shell energetics and simple interaction-depth sampling.

This module covers physical event quantities that rendering scenes consume but
must not reimplement.  It does not provide absolute material cross sections;
the caller supplies a dimensionless optical depth for an illustrative cell.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray


OXYGEN_K_BINDING_KEV = 0.5431


def photoelectron_kinetic_energy(
    photon_energy_keV: float,
    binding_energy_keV: float,
) -> float:
    """Return ``T_e = E_gamma - B_s`` for an accessible bound shell."""
    photon_energy_keV = float(photon_energy_keV)
    binding_energy_keV = float(binding_energy_keV)
    if not math.isfinite(photon_energy_keV) or photon_energy_keV <= 0.0:
        raise ValueError("photon_energy_keV must be finite and positive")
    if not math.isfinite(binding_energy_keV) or binding_energy_keV < 0.0:
        raise ValueError("binding_energy_keV must be finite and non-negative")
    kinetic = photon_energy_keV - binding_energy_keV
    if kinetic <= 0.0:
        raise ValueError("photon energy must lie above the selected shell edge")
    return kinetic


def sample_conditional_interaction_depths(
    entry: float,
    exit: float,
    optical_depth: float,
    size: int,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    """Sample exponential depths conditioned on interaction inside a cell.

    ``optical_depth = mu * (exit-entry)``.  Conditioning avoids inventing an
    absolute attenuation coefficient while preserving the true exponential
    free-path shape for the events that the artwork explicitly marks absorbed.
    """
    entry = float(entry)
    exit = float(exit)
    optical_depth = float(optical_depth)
    if not math.isfinite(entry) or not math.isfinite(exit) or exit <= entry:
        raise ValueError("exit must be finite and greater than entry")
    if not math.isfinite(optical_depth) or optical_depth <= 0.0:
        raise ValueError("optical_depth must be finite and positive")
    if not isinstance(size, (int, np.integer)) or size < 0:
        raise ValueError("size must be a non-negative integer")
    if not isinstance(rng, np.random.Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    if size == 0:
        return np.empty(0, dtype=np.float64)
    unit = rng.random(int(size))
    normalized = -np.log1p(-unit * (1.0 - math.exp(-optical_depth))) / optical_depth
    return entry + (exit - entry) * normalized


__all__ = [
    "OXYGEN_K_BINDING_KEV",
    "photoelectron_kinetic_energy",
    "sample_conditional_interaction_depths",
]
