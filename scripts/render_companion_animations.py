#!/usr/bin/env python3
"""Render three statistical companion animations for the release.

This module is deliberately a *rendering consumer* of :mod:`xpol_art`.  It
does not duplicate a cross-section, shell-energy relation, polar CDF, or
azimuth sampler.  The validated Sauter density and public inverse-CDF sampler
remain in ``src/xpol_art``; the code below only keeps latent samples coherent,
computes displayed finite-sample statistics, draws the artwork, and encodes
frames.

The three production outputs are native 1080p60 H.264 MP4 files in
landscape or vertical orientation:

``tracks_accumulation.mp4``
    True microscopic photoelectron directions accumulate into an azimuthal
    histogram.  ``M-hat`` is the finite-sample second-harmonic estimator and
    is explicitly distinguished from the Sauter ensemble expectation.

``polarization_degree.mp4``
    Fixed latent uniform variates are mapped through the validated cos(2 phi)
    inverse CDF while P changes.  Individual events therefore morph
    coherently instead of being independently resampled on every frame.

``polarization_angle.mp4``
    One validated fully polarized population is rigidly phase-rotated through
    180 degrees.  This is the exact translated distribution and makes the
    modulation-phase/EVPA relationship visually direct.

Examples
--------
Render all production companions into the ignored local-master directory::

    PYTHONPATH=src python3 scripts/render_companion_animations.py

Render one short, non-destructive smoke movie into ``/tmp``::

    PYTHONPATH=src python3 scripts/render_companion_animations.py \
        --only polarization_degree --quality draft --smoke \
        --output-dir /tmp/xpol-companion-smoke

Smoke outputs carry a ``_smoke`` suffix, so they cannot overwrite a master.
Frames are streamed to the shared atomic/fast-start encoder; no GIF or frame
dump is created.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final, Literal, TypeAlias, cast

import matplotlib

matplotlib.use("Agg")

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch
from numpy.typing import NDArray

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for entry in (str(ROOT), str(SRC)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from scripts.render_all import RawVideoEncoder  # noqa: E402
from scripts.render_profiles import PROFILES, output_directory, validate_encoded_video  # noqa: E402
from scripts.release_inventory import (  # noqa: E402
    ANIMATION_FPS,
    ANIMATION_SIZE,
    COMPANION_ANIMATION_NAMES,
)
from xpol_art import (  # noqa: E402
    OXYGEN_K_BINDING_KEV,
    invert_cos2_azimuth_cdf,
    photoelectron_kinetic_energy,
    sample_sauter_mu_phi,
    sauter_density,
    sauter_intrinsic_analyzing_power,
    sauter_local_analyzing_power,
)


FloatArray: TypeAlias = NDArray[np.float64]
RGBFrame: TypeAlias = NDArray[np.uint8]
AnimationName: TypeAlias = Literal[
    "tracks_accumulation",
    "polarization_degree",
    "polarization_angle",
]

ANIMATION_NAMES: Final[tuple[AnimationName, ...]] = cast(
    tuple[AnimationName, ...], COMPANION_ANIMATION_NAMES
)

PHOTON_ENERGY_KEV: Final = 6.0
KINETIC_ENERGY_KEV: Final = photoelectron_kinetic_energy(
    PHOTON_ENERGY_KEV, OXYGEN_K_BINDING_KEV
)
DEGREE_EVPA_RAD: Final = math.radians(20.0)

# Restrained release palette, shared in spirit with visualization/art_style.py.
BACKGROUND: Final = "#050816"
PANEL: Final = "#09142b"
WHITE: Final = "#f4fbff"
MUTED: Final = "#8294ad"
AXIS: Final = "#29405f"
CYAN: Final = "#4de9ff"
ICE: Final = "#b9f7ff"
VIOLET: Final = "#9e78ff"
MAGENTA: Final = "#ff63c3"
AMBER: Final = "#ffc65a"

_SMOOTHING_KERNEL: Final = np.asarray(
    [1.0, 2.0, 3.0, 2.0, 1.0], dtype=np.float64
)
_SMOOTHING_KERNEL /= np.sum(_SMOOTHING_KERNEL)


@dataclass(frozen=True)
class RenderQuality:
    """Encoding and preview-density settings for one render tier."""

    size: tuple[int, int]
    fps: int
    crf: int
    frame_scale: float
    visible_event_limit: int


QUALITIES: Final[dict[str, RenderQuality]] = {
    "draft": RenderQuality((960, 540), 15, 23, 0.28, 900),
    "production": RenderQuality(ANIMATION_SIZE, ANIMATION_FPS, 17, 1.0, 2800),
}

_DURATION_SECONDS: Final[dict[AnimationName, float]] = {
    "tracks_accumulation": 22.0,
    "polarization_degree": 12.8,
    "polarization_angle": 8.0,
}
MIN_ESTIMATOR_EVENTS: Final = 30


@dataclass(frozen=True)
class CompanionData:
    """Fixed microscopic polar sample and coherent azimuth latent variables."""

    mu: FloatArray
    theta: FloatArray
    local_analyzing_power: FloatArray
    unit_azimuth: FloatArray
    polarized_phi_zero: FloatArray
    radius_inner: FloatArray
    radius_outer: FloatArray
    ensemble_analyzing_power: float
    photon_energy_keV: float
    kinetic_energy_keV: float

    @property
    def event_count(self) -> int:
        return int(self.mu.size)


def make_companion_data(
    event_count: int = 12_000,
    *,
    seed: int = 17,
    photon_energy_keV: float = PHOTON_ENERGY_KEV,
) -> CompanionData:
    """Create fixed latent data through public, validated :mod:`xpol_art` APIs.

    The P=0 public sampler supplies both the Sauter polar marginal and uniform
    azimuth variates.  Reusing those variates in later inverse-CDF calls makes
    the degree morph temporally coherent without accessing sampler internals.
    """

    if not isinstance(event_count, (int, np.integer)) or event_count < 1:
        raise ValueError("event_count must be a positive integer")
    kinetic_energy_keV = photoelectron_kinetic_energy(
        photon_energy_keV, OXYGEN_K_BINDING_KEV
    )
    mu, uniform_phi = sample_sauter_mu_phi(
        kinetic_energy_keV,
        polarization=0.0,
        evpa_rad=0.0,
        size=int(event_count),
        seed=seed,
    )
    unit_azimuth = np.mod(uniform_phi, 2.0 * math.pi) / (2.0 * math.pi)
    local_analyzing_power = sauter_local_analyzing_power(
        mu, kinetic_energy_keV
    )
    polarized_phi_zero = invert_cos2_azimuth_cdf(
        unit_azimuth, local_analyzing_power, 0.0
    )
    theta = np.arccos(np.clip(mu, -1.0, 1.0))

    # Artwork mapping only: radial position is monotonic in the physical polar
    # angle measured from the incoming beam axis.  Segment length is symbolic.
    radius_center = 0.14 + 0.73 * theta / math.pi
    half_length = 0.030 + 0.022 * np.sin(theta) ** 2
    radius_inner = np.clip(radius_center - half_length, 0.08, 0.91)
    radius_outer = np.clip(radius_center + half_length, 0.10, 0.94)

    arrays = (
        mu,
        theta,
        local_analyzing_power,
        unit_azimuth,
        polarized_phi_zero,
        radius_inner,
        radius_outer,
    )
    for array in arrays:
        array.setflags(write=False)
    return CompanionData(
        mu=mu,
        theta=theta,
        local_analyzing_power=local_analyzing_power,
        unit_azimuth=unit_azimuth,
        polarized_phi_zero=polarized_phi_zero,
        radius_inner=radius_inner,
        radius_outer=radius_outer,
        ensemble_analyzing_power=sauter_intrinsic_analyzing_power(
            kinetic_energy_keV
        ),
        photon_energy_keV=float(photon_energy_keV),
        kinetic_energy_keV=kinetic_energy_keV,
    )


def make_track_data(
    event_count: int = 6_000,
    *,
    seed: int = 101,
    photon_energy_keV: float = PHOTON_ENERGY_KEV,
) -> tuple[CompanionData, FloatArray]:
    """Return a fixed true Sauter population in randomized event order."""

    data = make_companion_data(
        event_count, seed=seed, photon_energy_keV=photon_energy_keV
    )
    # The same public inverse-CDF kernel used by the main sampler gives the
    # true fully polarized microscopic directions for the accumulation story.
    phi = data.polarized_phi_zero.copy()
    phi.setflags(write=False)
    return data, phi


def degree_azimuths(
    data: CompanionData,
    polarization: float,
    evpa_rad: float = DEGREE_EVPA_RAD,
) -> FloatArray:
    """Map fixed latent variates to the exact conditional Sauter azimuths."""

    polarization = float(polarization)
    if not math.isfinite(polarization) or not 0.0 <= polarization <= 1.0:
        raise ValueError("polarization must lie in [0, 1]")
    return invert_cos2_azimuth_cdf(
        data.unit_azimuth,
        polarization * data.local_analyzing_power,
        float(evpa_rad),
    )


def angle_azimuths(data: CompanionData, evpa_rad: float) -> FloatArray:
    """Rigidly rotate a validated P=1 sample to the requested EVPA.

    Translating ``phi`` and ``psi`` by the same angle leaves the conditional
    Sauter density invariant.  This exact phase rotation preserves individual
    event identity and avoids frame-to-frame Monte Carlo flicker.
    """

    evpa_rad = float(evpa_rad)
    if not math.isfinite(evpa_rad):
        raise ValueError("evpa_rad must be finite")
    return np.mod(data.polarized_phi_zero + evpa_rad, 2.0 * math.pi)


def modulation_estimate(phi: FloatArray) -> tuple[float, float]:
    """Return finite-sample ``(M-hat, psi-hat)`` from the second harmonic."""

    phi = np.asarray(phi, dtype=np.float64)
    if phi.ndim != 1 or phi.size == 0 or np.any(~np.isfinite(phi)):
        raise ValueError("phi must be a non-empty finite one-dimensional array")
    harmonic = 2.0 * np.mean(np.exp(2.0j * phi))
    m_hat = float(abs(harmonic))
    psi_hat = float(np.mod(0.5 * np.angle(harmonic), math.pi))
    return m_hat, psi_hat


def expected_azimuth_density(
    phi: FloatArray,
    *,
    kinetic_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    quadrature_order: int = 96,
) -> FloatArray:
    """Numerically marginalize the validated Sauter density over cos(theta)."""

    phi = np.asarray(phi, dtype=np.float64)
    mu, weights = np.polynomial.legendre.leggauss(quadrature_order)
    density = sauter_density(
        mu[:, None],
        phi[None, :],
        kinetic_energy_keV,
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    return np.sum(weights[:, None] * density, axis=0)


def degree_polarization(progress: float) -> float:
    """Timeline for P: 0 hold -> 1 -> hold -> 0."""

    progress = float(np.clip(progress, 0.0, 1.0))
    hold = 42.0 / 384.0
    sweep = 150.0 / 384.0
    if progress <= hold:
        return 0.0
    if progress < hold + sweep:
        t = (progress - hold) / sweep
        return _smootherstep(t)
    if progress <= 2.0 * hold + sweep:
        return 1.0
    t = (progress - (2.0 * hold + sweep)) / sweep
    return 1.0 - _smootherstep(t)


def track_event_count(progress: float, event_count: int) -> int:
    """Use a 1 s entrance hold, 17 s accumulation, and 4 s final hold."""

    progress = float(np.clip(progress, 0.0, 1.0))
    elapsed = 22.0 * progress
    if elapsed <= 1.0:
        return 0
    if elapsed >= 18.0:
        return int(event_count)
    accumulation = _smootherstep((elapsed - 1.0) / 17.0)
    return int(round(event_count * accumulation))


def _smootherstep(value: float) -> float:
    value = float(np.clip(value, 0.0, 1.0))
    return value**3 * (value * (6.0 * value - 15.0) + 10.0)


def angle_evpa(progress: float) -> float:
    """Ease one complete axial EVPA half-turn with zero endpoint velocity."""

    return math.pi * _smootherstep(progress)


def _hex_rgba(color: str, alpha: float) -> tuple[float, float, float, float]:
    color = color.lstrip("#")
    return (
        int(color[0:2], 16) / 255.0,
        int(color[2:4], 16) / 255.0,
        int(color[4:6], 16) / 255.0,
        float(alpha),
    )


class StatisticalScene:
    """Persistent cinematic composition shared by the three animations."""

    def __init__(
        self,
        data: CompanionData,
        *,
        size: tuple[int, int] = (1920, 1080),
        visible_event_limit: int = 2800,
    ) -> None:
        self.data = data
        self.size = size
        self.portrait = size[1] > size[0]
        self.font_scale = size[0] / 1080 if self.portrait else 1.0
        self.visible_event_limit = max(1, int(visible_event_limit))
        dpi = 100.0
        # Agg truncates pixel sizes; avoid 8.54 inches becoming 853.999... px.
        inches = [pixels / dpi for pixels in size]
        for axis, pixels in enumerate(size):
            if int(inches[axis] * dpi) != pixels:
                inches[axis] = np.nextafter(inches[axis], np.inf)
        self.figure = Figure(
            figsize=inches,
            dpi=dpi,
            facecolor=BACKGROUND,
        )
        self.canvas = FigureCanvasAgg(self.figure)

        # A fixed, seed-stable star field ties the statistical views to the
        # cinematic set without competing with the data marks.
        backdrop = self.figure.add_axes([0.0, 0.0, 1.0, 1.0], zorder=0)
        backdrop.set_xlim(0.0, 1.0)
        backdrop.set_ylim(0.0, 1.0)
        backdrop.axis("off")
        rng = np.random.default_rng(20260831)
        stars = rng.random((84, 2))
        brightness = rng.uniform(0.08, 0.28, stars.shape[0])
        backdrop.scatter(
            stars[:, 0],
            stars[:, 1],
            s=rng.uniform(1.0, 4.0, stars.shape[0]),
            color=ICE,
            alpha=brightness,
            linewidths=0.0,
        )

        self.left = self.figure.add_axes([0.055, 0.135, 0.445, 0.710], zorder=2)
        self.right = self.figure.add_axes([0.585, 0.205, 0.355, 0.545], zorder=2)

        self.left.set_facecolor(BACKGROUND)
        self.left.set_aspect("equal")
        self.left.set_xlim(-1.18, 1.18)
        self.left.set_ylim(-1.18, 1.18)
        self.left.axis("off")
        self.left.add_patch(
            Circle((0.0, 0.0), 1.03, fill=False, color=CYAN, lw=1.0, alpha=0.30)
        )
        for radius in (0.52, 0.91):
            self.left.add_patch(
                Circle(
                    (0.0, 0.0),
                    radius,
                    fill=False,
                    color=AXIS,
                    lw=0.65,
                    alpha=0.26,
                    linestyle=(0, (2, 4)),
                )
            )
        self.left.scatter(
            [0.0], [0.0], s=160, facecolor=CYAN, alpha=0.08, linewidth=0.0, zorder=7
        )
        self.left.scatter(
            [0.0],
            [0.0],
            s=28,
            facecolor=WHITE,
            edgecolor=CYAN,
            linewidth=0.8,
            zorder=8,
        )

        self.strokes_glow = LineCollection(
            [], linewidths=2.8, capstyle="round", zorder=2
        )
        self.left.add_collection(self.strokes_glow)
        self.strokes = LineCollection([], linewidths=0.78, capstyle="round", zorder=4)
        self.left.add_collection(self.strokes)
        self.density_glow = LineCollection(
            [], linewidths=14.0, capstyle="round", zorder=2
        )
        self.left.add_collection(self.density_glow)
        self.density_ring = LineCollection(
            [], linewidths=3.8, capstyle="round", zorder=3
        )
        self.left.add_collection(self.density_ring)
        self.evpa_artist: FancyArrowPatch | None = None
        self.evpa_glow: FancyArrowPatch | None = None

        connector = Line2D(
            [0.485, 0.555],
            [0.505, 0.505],
            transform=self.figure.transFigure,
            color=CYAN,
            linewidth=1.0,
            alpha=0.24,
            linestyle=(0, (2, 5)),
            zorder=1,
        )
        self.figure.add_artist(connector)
        self.figure.text(
            0.523,
            0.505,
            "›",
            color=CYAN,
            alpha=0.48,
            fontsize=20,
            ha="center",
            va="center",
        )

        self.title = self.figure.text(
            0.056, 0.932, "", color=WHITE, fontsize=20, weight="medium"
        )
        self.subtitle = self.figure.text(
            0.056, 0.892, "", color=MUTED, fontsize=9.5
        )
        self.badge = self.figure.text(
            0.944,
            0.928,
            "",
            color=MAGENTA,
            fontsize=16,
            ha="right",
            va="top",
        )
        self.left_caption = self.figure.text(
            0.278,
            0.090,
            "READOUT DIRECTIONS",
            color=CYAN,
            fontsize=8.8,
            ha="center",
        )
        self.right_caption = self.figure.text(
            0.762,
            0.135,
            "AZIMUTH  φ",
            color=CYAN,
            fontsize=8.8,
            ha="center",
        )
        if self.portrait:
            self.left.set_position([0.083, 0.510, 0.750, 0.280])
            self.right.set_position([0.100, 0.318, 0.720, 0.121])
            connector.set_visible(False)
            for text in self.figure.texts:
                text.set_visible(False)

        self._phi_curve = np.linspace(0.0, 2.0 * math.pi, 481)
        self._histogram_edges = np.linspace(0.0, 2.0 * math.pi, 37)

    def update(
        self,
        phi: FloatArray,
        *,
        polarization: float,
        evpa_rad: float,
        title: str,
        subtitle: str,
        badge: str,
        shown_event_count: int | None = None,
        expected_label: str = "Sauter ensemble",
        inferred_evpa: bool = False,
    ) -> None:
        phi = np.asarray(phi, dtype=np.float64)
        shown_event_count = phi.size if shown_event_count is None else shown_event_count
        if phi.size:
            # Keep a stable prefix once the visual-density limit is reached;
            # resampling a changing linspace would make old strokes shimmer.
            visible = np.arange(
                min(phi.size, self.visible_event_limit), dtype=np.int64
            )
            self._set_strokes(phi[visible], visible)
            self._set_density_ring(phi)
        else:
            self.strokes.set_segments([])
            self.strokes_glow.set_segments([])
            self.density_ring.set_segments([])
            self.density_glow.set_segments([])
        if inferred_evpa and phi.size >= MIN_ESTIMATOR_EVENTS:
            m_hat, psi_hat = modulation_estimate(phi)
            inferred_polarization = min(
                m_hat / max(self.data.ensemble_analyzing_power, 1.0e-12), 1.0
            )
            self._set_evpa(psi_hat, inferred_polarization)
        elif inferred_evpa:
            self._set_evpa(0.0, 0.0)
        else:
            self._set_evpa(evpa_rad, polarization)
        self._set_histogram(
            phi,
            polarization=polarization,
            evpa_rad=evpa_rad,
            shown_event_count=shown_event_count,
            expected_label=expected_label,
        )
        if not self.portrait:
            self.title.set_text(title.upper())
            self.subtitle.set_text(subtitle.upper())
            self.badge.set_text(badge)

    def _set_strokes(self, phi: FloatArray, indices: NDArray[np.int64]) -> None:
        cosine = np.cos(phi)
        sine = np.sin(phi)
        inner = self.data.radius_inner[indices]
        outer = self.data.radius_outer[indices]
        segments = np.stack(
            (
                np.column_stack((inner * cosine, inner * sine)),
                np.column_stack((outer * cosine, outer * sine)),
            ),
            axis=1,
        )
        self.strokes.set_segments(segments)
        self.strokes_glow.set_segments(segments)
        theta_fraction = self.data.theta[indices] / math.pi
        cyan_rgb = np.asarray(_hex_rgba(CYAN, 1.0)[:3])
        amber_rgb = np.asarray(_hex_rgba(AMBER, 1.0)[:3])
        rgb = (
            (1.0 - theta_fraction[:, None]) * cyan_rgb[None, :]
            + theta_fraction[:, None] * amber_rgb[None, :]
        )
        alpha = (0.25 + 0.34 * np.sin(self.data.theta[indices]) ** 2)[:, None]
        self.strokes.set_colors(np.column_stack((rgb, alpha)))
        self.strokes_glow.set_colors(
            np.column_stack((rgb, np.full(indices.size, 0.035)))
        )

    def _set_density_ring(self, phi: FloatArray) -> None:
        histogram, _ = np.histogram(phi, bins=self._histogram_edges, density=True)
        smooth = np.convolve(
            np.tile(histogram, 3), _SMOOTHING_KERNEL, mode="same"
        )[histogram.size : 2 * histogram.size]
        peak = float(np.max(smooth))
        normalized = smooth / peak if peak > 0.0 else smooth
        centers = 0.5 * (self._histogram_edges[:-1] + self._histogram_edges[1:])
        angles = np.linspace(0.0, 2.0 * math.pi, 481)
        extended_centers = np.concatenate(
            (centers - 2.0 * math.pi, centers, centers + 2.0 * math.pi)
        )
        extended_density = np.tile(normalized, 3)
        ring_density = np.interp(angles, extended_centers, extended_density)
        radius = 1.075
        points = np.column_stack((radius * np.cos(angles), radius * np.sin(angles)))
        segments = np.stack((points[:-1], points[1:]), axis=1)
        surface_rgb = np.asarray(_hex_rgba(MAGENTA, 1.0)[:3])
        colors = np.empty((segments.shape[0], 4), dtype=np.float64)
        colors[:, :3] = surface_rgb
        colors[:, 3] = 0.02 + 0.72 * ring_density[:-1] ** 1.8
        self.density_ring.set_segments(segments)
        self.density_ring.set_colors(colors)
        glow_colors = colors.copy()
        glow_colors[:, 3] *= 0.12
        self.density_glow.set_segments(segments)
        self.density_glow.set_colors(glow_colors)

    def _set_evpa(self, evpa_rad: float, polarization: float) -> None:
        if self.evpa_artist is not None:
            self.evpa_artist.remove()
            self.evpa_artist = None
        if self.evpa_glow is not None:
            self.evpa_glow.remove()
            self.evpa_glow = None
        # At P=0, EVPA is physically undefined and intentionally absent.
        if polarization <= 1.0e-10:
            return
        length = 0.36 + 0.58 * float(polarization)
        direction = np.asarray((math.cos(evpa_rad), math.sin(evpa_rad)))
        start = -length * direction
        end = length * direction
        self.evpa_glow = FancyArrowPatch(
            start,
            end,
            arrowstyle="<|-|>",
            mutation_scale=14.0,
            color=MAGENTA,
            lw=7.0,
            alpha=0.10,
            zorder=6,
        )
        self.evpa_artist = FancyArrowPatch(
            start,
            end,
            arrowstyle="<|-|>",
            mutation_scale=13.0,
            color=MAGENTA,
            lw=1.6,
            alpha=0.88,
            zorder=7,
        )
        self.left.add_patch(self.evpa_glow)
        self.left.add_patch(self.evpa_artist)

    def _set_histogram(
        self,
        phi: FloatArray,
        *,
        polarization: float,
        evpa_rad: float,
        shown_event_count: int,
        expected_label: str,
    ) -> None:
        axis = self.right
        axis.clear()
        axis.set_facecolor(BACKGROUND)
        axis.set_xlim(0.0, 2.0 * math.pi)
        axis.set_xticks(np.linspace(0.0, 2.0 * math.pi, 5))
        axis.set_xticklabels(("0", "π/2", "π", "3π/2", "2π"))
        axis.set_yticks(())
        axis.tick_params(colors=MUTED, length=0, labelsize=(15*self.font_scale if self.portrait else 8.5), pad=8)
        for spine in axis.spines.values():
            spine.set_color(AXIS)
            spine.set_alpha(0.50)
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)
        axis.spines["left"].set_visible(False)
        axis.grid(axis="x", color=AXIS, alpha=0.16, lw=0.65)

        expected = expected_azimuth_density(
            self._phi_curve,
            kinetic_energy_keV=self.data.kinetic_energy_keV,
            polarization=polarization,
            evpa_rad=evpa_rad,
        )
        y_max = max(0.36, 1.10 * float(np.max(expected)))

        if phi.size:
            counts, edges = np.histogram(phi, bins=self._histogram_edges, density=True)
            y_max = max(y_max, 1.10 * float(np.max(counts)))
            axis.stairs(
                counts,
                edges,
                fill=False,
                color=AMBER,
                alpha=0.08,
                linewidth=6.0,
            )
            axis.stairs(
                counts,
                edges,
                fill=True,
                color=AMBER,
                alpha=0.24,
                edgecolor=AMBER,
                linewidth=1.05,
            )
            if phi.size >= MIN_ESTIMATOR_EVENTS:
                m_hat, psi_hat = modulation_estimate(phi)
        axis.set_ylim(0.0, y_max)

        axis.plot(
            self._phi_curve,
            expected,
            color=CYAN,
            lw=8.0,
            alpha=0.08,
        )
        axis.plot(
            self._phi_curve,
            expected,
            color=CYAN,
            lw=1.8,
            alpha=0.94,
        )
        if polarization > 1.0e-10:
            for phase in (
                evpa_rad % (2.0 * math.pi),
                (evpa_rad + math.pi) % (2.0 * math.pi),
            ):
                axis.axvline(phase, color=MAGENTA, lw=0.9, alpha=0.28)

        if self.portrait:
            axis.set_xticks(())
            return

        ensemble_m = self.data.ensemble_analyzing_power * polarization
        heading = f"N = {shown_event_count:,}"
        axis.set_title(
            heading,
            color=WHITE,
            fontsize=(19*self.font_scale if self.portrait else 12.0),
            loc="left",
            y=(1.36 if self.portrait else 1.090),
            pad=0,
        )
        if phi.size >= MIN_ESTIMATOR_EVENTS:
            statistics = f"M̂ {m_hat:.3f}   ·   M∞ {ensemble_m:.3f}"
            if polarization > 1.0e-10:
                statistics += f"   ·   ψ̂ {math.degrees(psi_hat):.1f}°"
        elif phi.size:
            statistics = (
                f"M̂, ψ̂ withheld until N ≥ {MIN_ESTIMATOR_EVENTS}"
                f"   ·   M∞ {ensemble_m:.3f}"
            )
        else:
            statistics = f"M∞ {ensemble_m:.3f}"
        axis.text(
            0.0,
            1.17 if self.portrait else 1.025,
            statistics,
            transform=axis.transAxes,
            color=MUTED,
            fontsize=(14*self.font_scale if self.portrait else 8.8),
            va="bottom",
        )
        axis.text(
            0.0 if self.portrait else 1.0,
            1.015 if self.portrait else 1.025,
            f"EVENTS  ·  {expected_label.upper()}",
            transform=axis.transAxes,
            color=MUTED,
            fontsize=(13*self.font_scale if self.portrait else 7.8),
            ha="left" if self.portrait else "right",
            va="bottom",
        )

    def frame(self) -> RGBFrame:
        self.canvas.draw()
        rgba = np.asarray(self.canvas.buffer_rgba(), dtype=np.uint8)
        return np.ascontiguousarray(rgba[:, :, :3])

    def close(self) -> None:
        self.figure.clear()


def render_companion_frame(
    name: AnimationName,
    progress: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    event_count: int | None = None,
) -> RGBFrame:
    """Render one independent RGB frame; useful for tests and still previews."""

    progress = float(np.clip(progress, 0.0, 1.0))
    if name == "tracks_accumulation":
        count = 6_000 if event_count is None else event_count
        data, master_phi = make_track_data(count)
        shown = track_event_count(progress, data.event_count)
        phi = master_phi[:shown]
        polarization = 1.0
        evpa_rad = 0.0
        title = "Tracks to polarization"
        subtitle = f"{data.photon_energy_keV:.1f} keV · O K shell · intrinsic directions"
        badge = f"N  {shown:,}"
        expected_label = "Sauter expectation"
    else:
        count = 12_000 if event_count is None else event_count
        data = make_companion_data(count)
        shown = data.event_count
        if name == "polarization_degree":
            polarization = degree_polarization(progress)
            evpa_rad = DEGREE_EVPA_RAD
            phi = degree_azimuths(data, polarization, evpa_rad)
            title = "Polarization degree"
            if polarization <= 1.0e-10:
                subtitle = (
                    f"{data.photon_energy_keV:.1f} keV · unpolarized · EVPA undefined"
                )
            else:
                subtitle = (
                    f"{data.photon_energy_keV:.1f} keV · fixed EVPA "
                    f"{math.degrees(evpa_rad):.0f}° · coherent events"
                )
            badge = f"Pₗ  {100.0 * polarization:3.0f}%"
        elif name == "polarization_angle":
            polarization = 1.0
            evpa_rad = angle_evpa(progress)
            phi = angle_azimuths(data, evpa_rad)
            title = "Polarization angle"
            subtitle = (
                f"{data.photon_energy_keV:.1f} keV · Pₗ 100% · coherent axial rotation"
            )
            degrees = math.degrees(evpa_rad)
            badge = f"ψ  {degrees:5.1f}°" if degrees < 179.95 else "ψ  180° ≡ 0°"
        else:
            raise KeyError(name)
        expected_label = "Sauter expectation"

    scene = StatisticalScene(data, size=size)
    try:
        scene.update(
            phi,
            polarization=polarization,
            evpa_rad=evpa_rad,
            title=title,
            subtitle=subtitle,
            badge=badge,
            shown_event_count=shown,
            expected_label=expected_label,
            inferred_evpa=name == "tracks_accumulation",
        )
        return scene.frame()
    finally:
        scene.close()


def _frame_count(name: AnimationName, quality: RenderQuality, smoke: bool) -> int:
    if smoke:
        return 4
    return max(
        2,
        int(round(_DURATION_SECONDS[name] * quality.fps * quality.frame_scale)),
    )


def _progress(index: int, frame_count: int) -> float:
    return index / max(1, frame_count - 1)


def _render_output_directory(
    quality_name: str,
    requested: Path | None,
    *,
    smoke: bool,
    format_name: str = "landscape",
) -> Path:
    """Route non-production output away from canonical animation masters."""
    return output_directory(ROOT, quality_name, requested, format_name, smoke=smoke)


def _validate_video(
    path: Path,
    *,
    size: tuple[int, int],
    fps: int,
    expected_frames: int,
) -> None:
    """Check that ffmpeg produced the requested H.264 master."""
    validate_encoded_video(path, size=size, fps=fps, expected_frames=expected_frames)


def _finish_validated_video(
    encoder: RawVideoEncoder,
    path: Path,
    *,
    size: tuple[int, int],
    fps: int,
    expected_frames: int,
) -> Path:
    """Validate the staged encode before atomically replacing a valid master."""

    staged_path = encoder.finish(promote=False)
    try:
        _validate_video(
            staged_path,
            size=size,
            fps=fps,
            expected_frames=expected_frames,
        )
    except BaseException:
        staged_path.unlink(missing_ok=True)
        raise
    os.replace(staged_path, path)
    return path


def render_animation(
    name: AnimationName,
    *,
    quality: RenderQuality,
    output_dir: Path,
    smoke: bool = False,
) -> Path:
    """Stream one animation to an atomic, validated MP4 output."""

    output_dir = Path(output_dir)
    suffix = "_smoke" if smoke else ""
    path = output_dir / f"{name}{suffix}.mp4"
    frame_count = _frame_count(name, quality, smoke)
    if name == "tracks_accumulation":
        data, master_phi = make_track_data(600 if smoke else 6_000)
    else:
        data = make_companion_data(900 if smoke else 12_000)
        master_phi = None
    scene = StatisticalScene(
        data,
        size=quality.size,
        visible_event_limit=min(quality.visible_event_limit, data.event_count),
    )
    encoder = RawVideoEncoder(path, quality.size, quality.fps, quality.crf)
    started = time.monotonic()
    try:
        for index in range(frame_count):
            progress = _progress(index, frame_count)
            if name == "tracks_accumulation":
                shown = track_event_count(progress, data.event_count)
                assert master_phi is not None
                phi = master_phi[:shown]
                polarization = 1.0
                evpa_rad = 0.0
                title = "Tracks to polarization"
                subtitle = (
                    f"{data.photon_energy_keV:.1f} keV · O K shell · "
                    "intrinsic directions"
                )
                badge = f"N  {shown:,}"
            elif name == "polarization_degree":
                shown = data.event_count
                polarization = degree_polarization(progress)
                evpa_rad = DEGREE_EVPA_RAD
                phi = degree_azimuths(data, polarization, evpa_rad)
                title = "Polarization degree"
                if polarization <= 1.0e-10:
                    subtitle = (
                        f"{data.photon_energy_keV:.1f} keV · unpolarized · "
                        "EVPA undefined"
                    )
                else:
                    subtitle = (
                        f"{data.photon_energy_keV:.1f} keV · fixed EVPA "
                        f"{math.degrees(evpa_rad):.0f}° · coherent events"
                    )
                badge = f"Pₗ  {100.0 * polarization:3.0f}%"
            else:
                shown = data.event_count
                polarization = 1.0
                evpa_rad = angle_evpa(progress)
                phi = angle_azimuths(data, evpa_rad)
                title = "Polarization angle"
                subtitle = (
                    f"{data.photon_energy_keV:.1f} keV · Pₗ 100% · "
                    "coherent axial rotation"
                )
                degrees = math.degrees(evpa_rad)
                badge = (
                    f"ψ  {degrees:5.1f}°"
                    if degrees < 179.95
                    else "ψ  180° ≡ 0°"
                )

            scene.update(
                phi,
                polarization=polarization,
                evpa_rad=evpa_rad,
                title=title,
                subtitle=subtitle,
                badge=badge,
                shown_event_count=shown,
                expected_label="Sauter expectation",
                inferred_evpa=name == "tracks_accumulation",
            )
            encoder.write(scene.frame())
            if index == 0 or (index + 1) % max(1, frame_count // 8) == 0:
                elapsed = time.monotonic() - started
                print(
                    f"  {name}: {index + 1:4d}/{frame_count} frames  {elapsed:6.1f}s",
                    flush=True,
                )
    except BaseException:
        encoder.abort()
        raise
    else:
        _finish_validated_video(
            encoder,
            path,
            size=quality.size,
            fps=quality.fps,
            expected_frames=frame_count,
        )
    finally:
        scene.close()
    return path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=tuple(PROFILES), default="landscape")
    parser.add_argument(
        "--only",
        action="append",
        choices=ANIMATION_NAMES,
        help="Render only this companion; repeat to select several.",
    )
    parser.add_argument(
        "--quality", choices=tuple(QUALITIES), default="production"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Destination directory. Production masters default to animations/<format>/1080p60/; "
            "draft and smoke output defaults under frames/."
        ),
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Render four frames per selection with a non-destructive _smoke suffix.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    quality = QUALITIES[args.quality]
    if args.quality == "production" or args.format == "vertical":
        quality = replace(quality, size=PROFILES[args.format].size if args.quality == "production" else PROFILES[args.format].preview_size,
                          fps=60 if args.quality == "production" else 30, frame_scale=1.0)
    selected: tuple[AnimationName, ...] = (
        tuple(args.only) if args.only else ANIMATION_NAMES
    )
    output_dir = _render_output_directory(
        args.quality, args.output_dir, smoke=args.smoke, format_name=args.format
    )
    for name in selected:
        print(
            f"Rendering {name} [{args.quality}{' smoke' if args.smoke else ''}]",
            flush=True,
        )
        path = render_animation(
            name,
            quality=quality,
            output_dir=output_dir,
            smoke=args.smoke,
        )
        print(f"  wrote {path} ({path.stat().st_size:,} bytes)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
