"""Coordinate-frame utilities for photon-local angular samples."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray


def photon_frame(
    photon_direction: ArrayLike,
    transverse_reference: ArrayLike,
) -> NDArray[np.float64]:
    """Return a right-handed photon frame as columns ``[e1, e2, k]``.

    ``e1`` is the transverse projection of ``transverse_reference`` and
    ``e2 = k cross e1``.  If the supplied reference is parallel to the photon,
    the least-aligned Cartesian axis supplies a deterministic fallback.
    """

    k = np.asarray(photon_direction, dtype=np.float64)
    reference = np.asarray(transverse_reference, dtype=np.float64)
    if k.shape != (3,) or reference.shape != (3,):
        raise ValueError("photon_direction and transverse_reference must have shape (3,)")
    if np.any(~np.isfinite(k)) or np.any(~np.isfinite(reference)):
        raise ValueError("frame vectors must be finite")

    k_norm = float(np.linalg.norm(k))
    if k_norm == 0.0:
        raise ValueError("photon_direction must be non-zero")
    k = k / k_norm

    reference_norm = float(np.linalg.norm(reference))
    if reference_norm == 0.0:
        raise ValueError("transverse_reference must be non-zero")
    reference = reference / reference_norm

    e1 = reference - np.dot(reference, k) * k
    e1_norm = float(np.linalg.norm(e1))
    if e1_norm < 1.0e-12:
        cartesian_axes = np.eye(3, dtype=np.float64)
        fallback = cartesian_axes[int(np.argmin(np.abs(cartesian_axes @ k)))]
        e1 = fallback - np.dot(fallback, k) * k
        e1_norm = float(np.linalg.norm(e1))

    e1 = e1 / e1_norm
    e2 = np.cross(k, e1)
    return np.column_stack((e1, e2, k))


def rotate_local_to_lab(
    directions_local: ArrayLike,
    photon_direction: ArrayLike,
    transverse_reference: ArrayLike,
) -> NDArray[np.float64]:
    """Rotate vectors from the photon-local frame into the laboratory frame.

    The last axis of ``directions_local`` must have length three; all leading
    dimensions are retained.  Unit-vector norms are preserved by the rotation.
    """

    local = np.asarray(directions_local, dtype=np.float64)
    if local.ndim == 0 or local.shape[-1] != 3:
        raise ValueError("directions_local must have a final dimension of length 3")
    if np.any(~np.isfinite(local)):
        raise ValueError("directions_local must be finite")
    basis = photon_frame(photon_direction, transverse_reference)
    return local @ basis.T


def rotate_lab_to_local(
    directions_lab: ArrayLike,
    photon_direction: ArrayLike,
    transverse_reference: ArrayLike,
) -> NDArray[np.float64]:
    """Rotate laboratory-frame vectors into the photon-local frame."""

    lab = np.asarray(directions_lab, dtype=np.float64)
    if lab.ndim == 0 or lab.shape[-1] != 3:
        raise ValueError("directions_lab must have a final dimension of length 3")
    if np.any(~np.isfinite(lab)):
        raise ValueError("directions_lab must be finite")
    basis = photon_frame(photon_direction, transverse_reference)
    return lab @ basis


__all__ = ["photon_frame", "rotate_lab_to_local", "rotate_local_to_lab"]
