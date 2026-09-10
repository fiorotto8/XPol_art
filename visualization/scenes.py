"""Finished 3-D scenes for the photoelectric-polarimetry visual set.

All probability densities and event directions enter through :mod:`xpol_art`.
This file contains geometry, camera, light, and narrative timing only.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from numbers import Integral
from pathlib import Path
from typing import Callable

import numpy as np
import pyvista as pv
from matplotlib.colors import LinearSegmentedColormap
from scipy.ndimage import gaussian_filter1d


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from xpol_art import (  # noqa: E402
    OXYGEN_K_BINDING_KEV,
    gaussian_angular_resolution_sigma,
    photoelectron_kinetic_energy,
    rotate_local_to_lab,
    sample_conditional_interaction_depths,
    sample_reconstructed_azimuths,
    sample_sauter_k,
    sauter_density,
    sauter_intrinsic_analyzing_power,
    sauter_modal_polar_angle,
    smear_axial_azimuths,
)

from visualization.art_style import (  # noqa: E402
    AMBER,
    CYAN,
    ICE,
    INK_2,
    MAGENTA,
    MUTED,
    ORANGE,
    TEAL,
    VIOLET,
    WHITE,
    add_arrow,
    add_box_edges,
    add_mesh,
    add_readout_grid,
    add_ring,
    add_segment,
    add_sphere,
    add_starfield,
    add_tube,
    draw_line_2d,
    draw_text,
    ease,
    make_plotter,
    modulation_ring_points,
    postprocess,
    pulse,
    render_image,
    track_polyline,
    trim_polyline,
    unit,
)
from visualization.histogram_overlay import composite_azimuth_histogram_overlay  # noqa: E402


MODEL_LABEL = "NORMALIZED SAUTER K-SHELL"
LAB_PHOTON_DIRECTION = np.array((0.0, 0.0, -1.0))
LAB_TRANSVERSE_REFERENCE = np.array((1.0, 0.0, 0.0))
LAB_ENTRANCE_Z = 2.72
LAB_READOUT_Z = -2.72
ACCUMULATION_PHOTON_ENERGY_KEV = 6.0
ACCUMULATION_POLARIZATION = 1.0
ACCUMULATION_EVPA_RAD = math.radians(34.0)
ACCUMULATION_MU100 = 0.48
ACCUMULATION_INFERENCE_START_COUNT = 18
ACCUMULATION_INFERENCE_FULL_COUNT = 260
COLORMAP = LinearSegmentedColormap.from_list(
    "xpol_energy_direction", [VIOLET, CYAN, "#78f4d0", AMBER]
)
DIRECTION_GLOBE_COLORMAP = LinearSegmentedColormap.from_list(
    "xpol_direction_globe", [INK_2, "#3b2f78", VIOLET, CYAN, ICE]
)
READOUT_SHADOW_COLORMAP = LinearSegmentedColormap.from_list(
    "xpol_readout_shadow", ["#201d49", VIOLET, MAGENTA]
)


def kinetic_energy(photon_energy_keV: float) -> float:
    return photoelectron_kinetic_energy(photon_energy_keV, OXYGEN_K_BINDING_KEV)


@lru_cache(maxsize=1)
def _surface_reference_density() -> float:
    mu = np.linspace(-1.0, 1.0, 321)
    phi = np.linspace(0.0, 2.0 * np.pi, 481, endpoint=False)
    mm, pp = np.meshgrid(mu, phi, indexing="ij")
    values = sauter_density(mm, pp, kinetic_energy(100.0), polarization=1.0, evpa_rad=0.0)
    return float(np.max(values))


def probability_surface_mesh(
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: float = 3.25,
    theta_resolution: int = 67,
    phi_resolution: int = 128,
    reference_density: float | None = None,
    photon_direction: tuple[float, float, float] = (0.0, 0.0, 1.0),
    transverse_reference: tuple[float, float, float] = (1.0, 0.0, 0.0),
) -> pv.PolyData:
    """Return a probability-volume surface with ``r**3 proportional to W``.

    A solid-angle wedge then has volume ``dV proportional to W dOmega``.  The
    density is normalized; no unsupported absolute cross-section rate is shown.
    """
    theta = np.linspace(0.0, np.pi, theta_resolution)
    phi = np.linspace(0.0, 2.0 * np.pi, phi_resolution, endpoint=False)
    tt, pp = np.meshgrid(theta, phi, indexing="ij")
    mu = np.cos(tt)
    density = sauter_density(
        mu,
        pp,
        kinetic_energy(photon_energy_keV),
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    if reference_density is None:
        reference_density = _surface_reference_density()
    radius = scale * np.cbrt(np.maximum(density / reference_density, 1.0e-9))
    sin_theta = np.sin(tt)
    center_array = np.asarray(center, dtype=float)
    local_points = np.column_stack(
        (
            (radius * sin_theta * np.cos(pp)).ravel(),
            (radius * sin_theta * np.sin(pp)).ravel(),
            (radius * mu).ravel(),
        )
    )
    points = rotate_local_to_lab(
        local_points,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    ) + center_array

    faces: list[int] = []
    for i in range(theta_resolution - 1):
        for j in range(phi_resolution):
            jn = (j + 1) % phi_resolution
            a = i * phi_resolution + j
            b = i * phi_resolution + jn
            c = (i + 1) * phi_resolution + jn
            d = (i + 1) * phi_resolution + j
            faces.extend((4, a, b, c, d))
    mesh = pv.PolyData(points, np.asarray(faces, dtype=np.int64))
    mesh["mu"] = mu.ravel(order="C")
    mesh["density"] = density.ravel(order="C")
    return mesh


def add_probability_surface(
    plotter: pv.Plotter,
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: float = 3.25,
    opacity: float = 0.48,
    photon_direction: tuple[float, float, float] = (0.0, 0.0, 1.0),
    transverse_reference: tuple[float, float, float] = (1.0, 0.0, 0.0),
    contour_count: int = 7,
) -> pv.PolyData:
    mesh = probability_surface_mesh(
        photon_energy_keV,
        polarization,
        evpa_rad,
        center=center,
        scale=scale,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    )
    plotter.add_mesh(
        mesh,
        scalars="mu",
        cmap=COLORMAP,
        clim=(-1.0, 1.0),
        opacity=opacity,
        show_scalar_bar=False,
        smooth_shading=True,
        ambient=0.22,
        diffuse=0.72,
        specular=0.88,
        specular_power=45,
    )
    # Sparse probability contours make the object read as a measured field,
    # without adding coordinate axes or a conventional plot grid.
    phi_values = np.linspace(0.0, 2.0 * np.pi, contour_count, endpoint=False)
    theta_values = np.linspace(0.08, np.pi - 0.08, 88)
    for phi in phi_values:
        mu = np.cos(theta_values)
        pp = np.full_like(mu, phi)
        density = sauter_density(
            mu,
            pp,
            kinetic_energy(photon_energy_keV),
            polarization=polarization,
            evpa_rad=evpa_rad,
        )
        radius = scale * np.cbrt(np.maximum(density / _surface_reference_density(), 1.0e-9))
        local_points = np.column_stack(
            (
                radius * np.sin(theta_values) * np.cos(phi),
                radius * np.sin(theta_values) * np.sin(phi),
                radius * mu,
            )
        )
        points = rotate_local_to_lab(
            local_points,
            photon_direction=photon_direction,
            transverse_reference=transverse_reference,
        ) + np.asarray(center)
        add_tube(plotter, points, 0.007, ICE, opacity=0.10, n_sides=5)
    return mesh


def direction_globe_mesh(
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    radius: float = 2.08,
    theta_resolution: int = 67,
    phi_resolution: int = 128,
    photon_direction: tuple[float, float, float] = (0.0, 0.0, 1.0),
    transverse_reference: tuple[float, float, float] = (1.0, 0.0, 0.0),
) -> pv.PolyData:
    """Map the exact angular density onto a fixed-radius direction sphere.

    Unlike :func:`probability_surface_mesh`, radius carries no probability
    information here.  Every point is an initial direction; the scalar field's
    color and brightness encode the normalized Sauter density.
    """

    radius = float(radius)
    if not math.isfinite(radius) or radius <= 0.0:
        raise ValueError("radius must be finite and positive")
    if theta_resolution < 3 or phi_resolution < 4:
        raise ValueError("direction globe resolution is too small")

    theta = np.linspace(0.0, np.pi, theta_resolution)
    phi = np.linspace(0.0, 2.0 * np.pi, phi_resolution, endpoint=False)
    tt, pp = np.meshgrid(theta, phi, indexing="ij")
    mu = np.cos(tt)
    density = sauter_density(
        mu,
        pp,
        kinetic_energy(photon_energy_keV),
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    relative_density = density / float(np.max(density))
    local_points = radius * np.column_stack(
        (
            (np.sin(tt) * np.cos(pp)).ravel(),
            (np.sin(tt) * np.sin(pp)).ravel(),
            mu.ravel(),
        )
    )
    points = rotate_local_to_lab(
        local_points,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    ) + np.asarray(center, dtype=float)

    faces: list[int] = []
    for i in range(theta_resolution - 1):
        for j in range(phi_resolution):
            jn = (j + 1) % phi_resolution
            a = i * phi_resolution + j
            b = i * phi_resolution + jn
            c = (i + 1) * phi_resolution + jn
            d = (i + 1) * phi_resolution + j
            faces.extend((4, a, b, c, d))
    mesh = pv.PolyData(points, np.asarray(faces, dtype=np.int64))
    mesh["relative_density"] = relative_density.ravel(order="C")
    mesh["mu"] = mu.ravel(order="C")
    return mesh


def add_direction_globe(
    plotter: pv.Plotter,
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    radius: float = 2.08,
    photon_direction: tuple[float, float, float] = (0.0, 0.0, 1.0),
    transverse_reference: tuple[float, float, float] = (1.0, 0.0, 0.0),
) -> pv.PolyData:
    """Render a glass direction sphere whose brightness is probability."""

    mesh = direction_globe_mesh(
        photon_energy_keV,
        polarization,
        evpa_rad,
        radius=radius,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    )
    # Render back and front faces separately.  A translucent globe otherwise
    # hides one of the two EVPA-opposite maxima behind the near hemisphere.
    plotter.add_mesh(
        mesh,
        scalars="relative_density",
        cmap=DIRECTION_GLOBE_COLORMAP,
        clim=(0.0, 1.0),
        opacity=0.42,
        culling="front",
        show_scalar_bar=False,
        smooth_shading=True,
        ambient=0.96,
        diffuse=0.04,
        specular=0.0,
    )
    plotter.add_mesh(
        mesh,
        scalars="relative_density",
        cmap=DIRECTION_GLOBE_COLORMAP,
        clim=(0.0, 1.0),
        opacity=0.50,
        culling="back",
        show_scalar_bar=False,
        smooth_shading=True,
        ambient=0.94,
        diffuse=0.06,
        specular=0.0,
    )
    return mesh


def add_readout_azimuth_shadow(
    plotter: pv.Plotter,
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    radius: float = 1.58,
    z: float = LAB_READOUT_Z + 0.15,
    samples: int = 144,
) -> pv.PolyData:
    """Project the true Sauter azimuth marginal onto the readout plane.

    The glow is the normalized microscopic marginal ``integral W d(cos theta)``.
    It is a statistical direction guide, not a simulated detector hit pattern
    and contains no detector-resolution attenuation.
    """

    if samples < 16:
        raise ValueError("readout shadow requires at least 16 azimuth samples")
    phi = np.linspace(0.0, 2.0 * np.pi, samples + 1)
    analyzing_power = sauter_intrinsic_analyzing_power(
        kinetic_energy(photon_energy_keV)
    )
    marginal = 1.0 + polarization * analyzing_power * np.cos(
        2.0 * (phi - evpa_rad)
    )
    relative = marginal / float(np.max(marginal))
    band_width = 0.50 * relative
    inner_radius = radius - 0.5 * band_width
    outer_radius = radius + 0.5 * band_width

    local_inner = np.column_stack(
        (inner_radius * np.cos(phi), inner_radius * np.sin(phi), np.zeros_like(phi))
    )
    local_outer = np.column_stack(
        (outer_radius * np.cos(phi), outer_radius * np.sin(phi), np.zeros_like(phi))
    )
    local_points = np.empty((2 * phi.size, 3), dtype=float)
    local_points[0::2] = local_inner
    local_points[1::2] = local_outer
    points = rotate_local_to_lab(
        local_points,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
    )
    points[:, 2] += z

    faces: list[int] = []
    for i in range(samples):
        a = 2 * i
        faces.extend((4, a, a + 1, a + 3, a + 2))
    mesh = pv.PolyData(points, np.asarray(faces, dtype=np.int64))
    mesh["relative_azimuth_density"] = np.repeat(relative, 2)
    if polarization > 1.0e-8:
        plotter.add_mesh(
            mesh,
            scalars="relative_azimuth_density",
            cmap=READOUT_SHADOW_COLORMAP,
            clim=(0.0, 1.0),
            opacity=0.42,
            show_scalar_bar=False,
            smooth_shading=True,
            ambient=0.92,
            diffuse=0.08,
            specular=0.0,
        )
    else:
        add_mesh(
            plotter,
            mesh,
            CYAN,
            opacity=0.27,
            smooth=True,
            ambient=0.90,
            specular=0.04,
        )
    return mesh


def add_polarized_photon(
    plotter: pv.Plotter,
    *,
    vertex: np.ndarray = np.zeros(3),
    photon_direction: np.ndarray = LAB_PHOTON_DIRECTION,
    transverse_reference: np.ndarray = LAB_TRANSVERSE_REFERENCE,
    length: float = 4.8,
    evpa_rad: float = 0.0,
    opacity: float = 1.0,
    bars: int = 0,
) -> None:
    vertex = np.asarray(vertex, dtype=float)
    photon_direction = unit(photon_direction)
    start = vertex - photon_direction * length
    add_segment(plotter, start, vertex, 0.035, CYAN, opacity=0.34 * opacity)
    add_segment(plotter, start + photon_direction * 0.15, vertex, 0.012, ICE, opacity=opacity)
    add_arrow(
        plotter,
        start,
        photon_direction,
        length - 0.08,
        CYAN,
        opacity=0.64 * opacity,
        shaft_radius=0.009,
    )
    evpa_local = np.array((math.cos(evpa_rad), math.sin(evpa_rad), 0.0))
    evpa_direction = rotate_local_to_lab(
        evpa_local,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    )
    for distance in np.linspace(0.55, max(0.56, length - 0.55), bars):
        envelope = math.sin(math.pi * distance / length) ** 0.7
        half = (0.25 + 0.18 * envelope)
        center = start + photon_direction * distance
        a = center - half * evpa_direction
        b = center + half * evpa_direction
        add_segment(plotter, a, b, 0.018, MAGENTA, opacity=0.76 * opacity)


def add_evpa_axis(
    plotter: pv.Plotter,
    evpa_rad: float,
    *,
    center: np.ndarray = np.zeros(3),
    length: float = 0.78,
    opacity: float = 0.9,
    photon_direction: np.ndarray = LAB_PHOTON_DIRECTION,
    transverse_reference: np.ndarray = LAB_TRANSVERSE_REFERENCE,
    shaft_radius: float = 0.012,
) -> None:
    local_direction = np.array((math.cos(evpa_rad), math.sin(evpa_rad), 0.0))
    direction = rotate_local_to_lab(
        local_direction,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    )
    center = np.asarray(center, dtype=float)
    add_arrow(
        plotter,
        center,
        direction,
        length,
        MAGENTA,
        opacity=opacity,
        shaft_radius=shaft_radius,
    )
    add_arrow(
        plotter,
        center,
        -direction,
        length,
        MAGENTA,
        opacity=opacity,
        shaft_radius=shaft_radius,
    )


def _add_sample_cloud(
    plotter: pv.Plotter,
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
    *,
    center: np.ndarray = np.zeros(3),
    size: int = 18,
    scale: float = 2.35,
    seed: int = 14,
    prominent: int = 3,
    photon_direction: np.ndarray = LAB_PHOTON_DIRECTION,
    transverse_reference: np.ndarray = LAB_TRANSVERSE_REFERENCE,
) -> np.ndarray:
    local_directions = sample_sauter_k(
        kinetic_energy(photon_energy_keV),
        polarization=polarization,
        evpa_rad=evpa_rad,
        size=size,
        sampling="stratified",
    )
    rng = np.random.default_rng(seed + 29)
    radii = scale * (0.45 + 0.55 * rng.random(size) ** (1.0 / 3.0))
    directions = rotate_local_to_lab(
        local_directions,
        photon_direction=photon_direction,
        transverse_reference=transverse_reference,
    )
    points = np.asarray(center)[None, :] + directions * radii[:, None]
    cloud = pv.PolyData(points)
    plotter.add_mesh(
        cloud,
        color=ICE,
        opacity=0.38,
        point_size=3.4,
        render_points_as_spheres=True,
        emissive=True,
    )
    for index in np.linspace(1, size - 2, prominent, dtype=int):
        direction = directions[index]
        length = float(rng.uniform(1.55, 2.15))
        add_segment(
            plotter,
            center,
            np.asarray(center) + direction * length,
            0.009,
            AMBER,
            opacity=0.46,
        )
    return directions


def _add_energy_detector_reference(plotter: pv.Plotter) -> None:
    """Add a restrained entrance/readout frame around the DCS sculpture."""

    xy_bounds = (-3.15, 3.15, -2.15, 2.15)
    detector_bounds = (*xy_bounds, LAB_READOUT_Z, LAB_ENTRANCE_Z)
    add_box_edges(plotter, detector_bounds, CYAN, radius=0.007, opacity=0.11)

    entrance = pv.Box(bounds=(*xy_bounds, LAB_ENTRANCE_Z - 0.045, LAB_ENTRANCE_Z))
    add_mesh(
        plotter,
        entrance,
        ICE,
        opacity=0.060,
        smooth=True,
        ambient=0.40,
        specular=0.72,
    )
    add_box_edges(
        plotter,
        (*xy_bounds, LAB_ENTRANCE_Z - 0.045, LAB_ENTRANCE_Z),
        ICE,
        radius=0.009,
        opacity=0.28,
    )

    readout = pv.Box(bounds=(*xy_bounds, LAB_READOUT_Z, LAB_READOUT_Z + 0.11))
    add_mesh(
        plotter,
        readout,
        INK_2,
        opacity=0.84,
        smooth=True,
        metallic=0.22,
        roughness=0.23,
    )
    add_readout_grid(
        plotter,
        xy_bounds,
        LAB_READOUT_Z + 0.115,
        spacing=0.38,
        color=CYAN,
        opacity=0.24,
        radius=0.0045,
    )


def _add_angular_cues(
    plotter: pv.Plotter,
    photon_energy_keV: float,
    polarization: float,
    evpa_rad: float,
) -> float:
    """Show one modal theta ray and a compact transverse phi reference."""

    polarized = polarization > 1.0e-8
    cue_azimuth = evpa_rad if polarized else 0.0
    theta_peak = sauter_modal_polar_angle(
        kinetic_energy(photon_energy_keV),
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    theta_arc = np.linspace(0.0, theta_peak, 42)
    local_arc = 0.72 * np.column_stack(
        (
            np.sin(theta_arc) * math.cos(cue_azimuth),
            np.sin(theta_arc) * math.sin(cue_azimuth),
            np.cos(theta_arc),
        )
    )
    lab_arc = rotate_local_to_lab(
        local_arc,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    add_tube(plotter, lab_arc, 0.014, CYAN, opacity=0.88, n_sides=8)

    modal_local = np.array(
        (
            math.sin(theta_peak) * math.cos(cue_azimuth),
            math.sin(theta_peak) * math.sin(cue_azimuth),
            math.cos(theta_peak),
        )
    )
    modal_lab = rotate_local_to_lab(
        modal_local,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    if polarized:
        add_segment(plotter, np.zeros(3), 2.02 * modal_lab, 0.012, AMBER, opacity=0.76)
        add_sphere(
            plotter,
            2.02 * modal_lab,
            0.038,
            AMBER,
            opacity=0.90,
            theta_resolution=12,
            phi_resolution=10,
        )
    else:
        cone_phi = np.linspace(0.0, 2.0 * math.pi, 97)
        cone_local = 1.08 * np.column_stack(
            (
                math.sin(theta_peak) * np.cos(cone_phi),
                math.sin(theta_peak) * np.sin(cone_phi),
                np.full_like(cone_phi, math.cos(theta_peak)),
            )
        )
        cone_lab = rotate_local_to_lab(
            cone_local,
            LAB_PHOTON_DIRECTION,
            LAB_TRANSVERSE_REFERENCE,
        )
        add_tube(plotter, cone_lab, 0.012, ICE, opacity=0.70, n_sides=8)

    phi_circle = np.linspace(0.0, 2.0 * math.pi, 97)
    local_circle = 0.62 * np.column_stack(
        (np.cos(phi_circle), np.sin(phi_circle), np.zeros_like(phi_circle))
    )
    lab_circle = rotate_local_to_lab(
        local_circle,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    lab_circle[:, 2] += 0.045
    add_tube(plotter, lab_circle, 0.006, ICE, opacity=0.19, n_sides=6)

    if polarized:
        phi_sector = np.linspace(0.0, evpa_rad, 28)
        local_sector = 0.66 * np.column_stack(
            (np.cos(phi_sector), np.sin(phi_sector), np.zeros_like(phi_sector))
        )
        lab_sector = rotate_local_to_lab(
            local_sector,
            LAB_PHOTON_DIRECTION,
            LAB_TRANSVERSE_REFERENCE,
        )
        lab_sector[:, 2] += 0.055
        add_tube(plotter, lab_sector, 0.014, MAGENTA, opacity=0.88, n_sides=8)
    return theta_peak


def _add_evpa_glyph(plotter: pv.Plotter, evpa_rad: float) -> None:
    """Draw a compact entrance-plane reference, EVPA bar, and psi arc."""

    center = np.array((0.0, 0.0, LAB_ENTRANCE_Z + 0.09))
    reference = rotate_local_to_lab(
        np.array((1.0, 0.0, 0.0)),
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    add_segment(
        plotter,
        center,
        center + 1.05 * reference,
        0.006,
        ICE,
        opacity=0.42,
    )
    add_evpa_axis(
        plotter,
        evpa_rad,
        center=center,
        length=0.98,
        opacity=0.96,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
        shaft_radius=0.011,
    )
    psi_arc = np.linspace(0.0, evpa_rad, 32)
    local_arc = 0.52 * np.column_stack(
        (np.cos(psi_arc), np.sin(psi_arc), np.zeros_like(psi_arc))
    )
    lab_arc = rotate_local_to_lab(
        local_arc,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    ) + center
    add_tube(plotter, lab_arc, 0.012, MAGENTA, opacity=0.94, n_sides=8)


def cross_section_frame(
    photon_energy_keV: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    polarization: float = 1.0,
    evpa_rad: float = math.radians(28.0),
    orbit: float = 0.0,
    annotate: bool = True,
    camera_zoom: float = 1.0,
    sample_direction_count: int = 3,
    show_angular_cues: bool = True,
    show_readout_shadow: bool = False,
) -> np.ndarray:
    if (
        isinstance(sample_direction_count, bool)
        or not isinstance(sample_direction_count, int)
        or sample_direction_count < 0
    ):
        raise ValueError("sample_direction_count must be a non-negative integer")
    angle = -0.91 + orbit
    camera = (13.0 * math.cos(angle), 13.0 * math.sin(angle), 6.0)
    plotter = make_plotter(size, camera_position=camera, focal_point=(0.0, 0.0, -0.05))
    plotter.camera.view_angle = 32.0
    add_starfield(
        plotter,
        rng=np.random.default_rng(721),
        count=34,
        bounds=(-10, 10, -8, 8, -5, 8),
        opacity=0.19,
    )
    _add_energy_detector_reference(plotter)
    if show_readout_shadow:
        add_readout_azimuth_shadow(
            plotter,
            photon_energy_keV,
            polarization,
            evpa_rad,
        )
    add_probability_surface(
        plotter,
        photon_energy_keV,
        polarization,
        evpa_rad,
        scale=2.92,
        opacity=0.50,
        photon_direction=tuple(LAB_PHOTON_DIRECTION),
        transverse_reference=tuple(LAB_TRANSVERSE_REFERENCE),
        contour_count=7,
    )
    _add_sample_cloud(
        plotter,
        photon_energy_keV,
        polarization,
        evpa_rad,
        size=18,
        scale=2.48,
        seed=314,
        prominent=sample_direction_count,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
    )
    add_polarized_photon(
        plotter,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
        length=4.75,
        evpa_rad=evpa_rad,
        bars=0,
    )
    if polarization > 1.0e-8:
        _add_evpa_glyph(plotter, evpa_rad)
    if show_angular_cues:
        theta_peak = _add_angular_cues(
            plotter,
            photon_energy_keV,
            polarization,
            evpa_rad,
        )
    else:
        theta_peak = sauter_modal_polar_angle(
            kinetic_energy(photon_energy_keV),
            polarization=polarization,
            evpa_rad=evpa_rad,
        )
    add_sphere(plotter, (0.0, 0.0, 0.0), 0.16, WHITE, opacity=1.0)
    add_sphere(plotter, (0.0, 0.0, 0.0), 0.31, CYAN, opacity=0.12)
    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.15, grain=0.003)
    if annotate:
        width, height = size
        image = draw_text(
            image,
            MODEL_LABEL,
            (int(0.055 * width), int(0.075 * height)),
            max(15, int(height * 0.018)),
            CYAN,
            weight="medium",
            tracking=max(1, int(height / 500)),
        )
        image = draw_text(
            image,
            "3D EMISSION PROBABILITY",
            (int(0.055 * width), int(0.115 * height)),
            max(28, int(height * 0.038)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            f"Eγ {photon_energy_keV:05.1f} keV   ·   Tₑ {kinetic_energy(photon_energy_keV):05.2f} keV   ·   Pₗ {polarization * 100:3.0f}%",
            (int(0.056 * width), int(0.158 * height)),
            max(16, int(height * 0.021)),
            MUTED,
        )
        image = draw_text(
            image,
            f"θpeak {math.degrees(theta_peak):04.1f}°   ·   energy shifts the polar distribution",
            (int(0.055 * width), int(0.825 * height)),
            max(16, int(height * 0.021)),
            CYAN,
            weight="medium",
        )
        phi_caption = (
            "φmax = ψ, ψ + π   ·   polarization orients the lobe pair"
            if polarization > 1.0e-8
            else "φ uniform   ·   no preferred azimuth   ·   ψ undefined"
        )
        image = draw_text(
            image,
            phi_caption,
            (int(0.055 * width), int(0.865 * height)),
            max(16, int(height * 0.021)),
            MAGENTA if polarization > 1.0e-8 else ICE,
            weight="medium",
        )
        image = draw_text(
            image,
            "TOP  ·  X-RAY ENTRANCE   ↓",
            (int(0.945 * width), int(0.095 * height)),
            max(14, int(height * 0.017)),
            ICE,
            anchor="ra",
            tracking=max(1, int(height / 620)),
        )
        image = draw_text(
            image,
            "BOTTOM  ·  PIXEL READOUT",
            (int(0.945 * width), int(0.865 * height)),
            max(14, int(height * 0.017)),
            TEAL,
            anchor="ra",
            tracking=max(1, int(height / 620)),
        )
        image = draw_text(
            image,
            (
                f"POLARIZATION ANGLE  ψ = {math.degrees(evpa_rad):04.1f}°"
                if polarization > 1.0e-8
                else "UNPOLARIZED BEAM  ·  EVPA NOT DEFINED"
            ),
            (int(0.945 * width), int(0.135 * height)),
            max(14, int(height * 0.017)),
            MAGENTA if polarization > 1.0e-8 else ICE,
            anchor="ra",
            tracking=max(1, int(height / 620)),
        )
        image = draw_text(
            image,
            "probability volume  ·  r³ scales with normalized dσ/dΩ",
            (int(0.945 * width), int((0.91 if show_readout_shadow else 0.92) * height)),
            max(15, int(height * 0.019)),
            MUTED,
            anchor="ra",
        )
        if show_readout_shadow:
            image = draw_text(
                image,
                "readout glow  ·  true azimuth marginal  ∫ W d(cos θ)",
                (int(0.945 * width), int(0.95 * height)),
                max(14, int(height * 0.017)),
                MAGENTA if polarization > 1.0e-8 else CYAN,
                anchor="ra",
            )
        if photon_energy_keV < 3.0:
            image = draw_text(
                image,
                "low-β illustrative extrapolation",
                (int(0.055 * width), int(0.905 * height)),
                max(13, int(height * 0.016)),
                MUTED,
            )
    return image


def direction_globe_frame(
    photon_energy_keV: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    polarization: float = 1.0,
    evpa_rad: float = math.radians(28.0),
    orbit: float = 0.0,
    annotate: bool = True,
    camera_zoom: float = 1.0,
) -> np.ndarray:
    """Render an alternate fixed-radius view of the emission distribution."""

    angle = -0.91 + orbit
    camera = (12.7 * math.cos(angle), 12.7 * math.sin(angle), 1.85)
    plotter = make_plotter(size, camera_position=camera, focal_point=(0.0, 0.0, -0.06))
    plotter.camera.view_angle = 32.0
    add_starfield(
        plotter,
        rng=np.random.default_rng(913),
        count=30,
        bounds=(-10, 10, -8, 8, -5, 8),
        opacity=0.17,
    )
    _add_energy_detector_reference(plotter)
    add_readout_azimuth_shadow(
        plotter,
        photon_energy_keV,
        polarization,
        evpa_rad,
    )
    add_direction_globe(
        plotter,
        photon_energy_keV,
        polarization,
        evpa_rad,
        radius=2.08,
        photon_direction=tuple(LAB_PHOTON_DIRECTION),
        transverse_reference=tuple(LAB_TRANSVERSE_REFERENCE),
    )
    add_polarized_photon(
        plotter,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
        length=4.75,
        evpa_rad=evpa_rad,
        bars=0,
    )
    if polarization > 1.0e-8:
        _add_evpa_glyph(plotter, evpa_rad)
    add_sphere(plotter, (0.0, 0.0, 0.0), 0.15, WHITE, opacity=1.0)
    add_sphere(plotter, (0.0, 0.0, 0.0), 0.29, CYAN, opacity=0.12)
    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.22, grain=0.0025)

    if not annotate:
        return image
    theta_peak = sauter_modal_polar_angle(
        kinetic_energy(photon_energy_keV),
        polarization=polarization,
        evpa_rad=evpa_rad,
    )
    width, height = size
    image = draw_text(
        image,
        MODEL_LABEL,
        (int(0.055 * width), int(0.075 * height)),
        max(15, int(height * 0.018)),
        CYAN,
        weight="medium",
        tracking=max(1, int(height / 500)),
    )
    image = draw_text(
        image,
        "EMISSION DIRECTION GLOBE",
        (int(0.055 * width), int(0.115 * height)),
        max(27, int(height * 0.036)),
        WHITE,
        weight="medium",
    )
    image = draw_text(
        image,
        f"Eγ {photon_energy_keV:05.1f} keV   ·   Tₑ {kinetic_energy(photon_energy_keV):05.2f} keV   ·   Pₗ {polarization * 100:3.0f}%",
        (int(0.056 * width), int(0.158 * height)),
        max(16, int(height * 0.021)),
        MUTED,
    )
    image = draw_text(
        image,
        "fixed sphere = all possible initial directions",
        (int(0.055 * width), int(0.805 * height)),
        max(16, int(height * 0.021)),
        ICE,
        weight="medium",
    )
    image = draw_text(
        image,
        f"relative brightness scales with W(θ,φ)   ·   frame-normalized   ·   θpeak = {math.degrees(theta_peak):04.1f}°",
        (int(0.055 * width), int(0.845 * height)),
        max(16, int(height * 0.021)),
        CYAN,
        weight="medium",
    )
    globe_caption = (
        "two bright sectors align with EVPA at φ = ψ, ψ + π"
        if polarization > 1.0e-8
        else "bright latitude band is uniform in φ   ·   ψ undefined"
    )
    image = draw_text(
        image,
        globe_caption,
        (int(0.055 * width), int(0.885 * height)),
        max(16, int(height * 0.021)),
        MAGENTA if polarization > 1.0e-8 else ICE,
        weight="medium",
    )
    image = draw_text(
        image,
        "TOP  ·  X-RAY ENTRANCE   ↓",
        (int(0.945 * width), int(0.095 * height)),
        max(14, int(height * 0.017)),
        ICE,
        anchor="ra",
        tracking=max(1, int(height / 620)),
    )
    image = draw_text(
        image,
        (
            f"POLARIZATION ANGLE  ψ = {math.degrees(evpa_rad):04.1f}°"
            if polarization > 1.0e-8
            else "UNPOLARIZED BEAM  ·  EVPA NOT DEFINED"
        ),
        (int(0.945 * width), int(0.135 * height)),
        max(14, int(height * 0.017)),
        MAGENTA if polarization > 1.0e-8 else ICE,
        anchor="ra",
        tracking=max(1, int(height / 620)),
    )
    image = draw_text(
        image,
        "BOTTOM  ·  PIXEL READOUT",
        (int(0.945 * width), int(0.865 * height)),
        max(14, int(height * 0.017)),
        TEAL,
        anchor="ra",
        tracking=max(1, int(height / 620)),
    )
    image = draw_text(
        image,
        "globe radius is a direction guide  ·  not electron range",
        (int(0.945 * width), int(0.91 * height)),
        max(15, int(height * 0.019)),
        MUTED,
        anchor="ra",
    )
    image = draw_text(
        image,
        "readout glow = true azimuth marginal  ∫ W d(cos θ)",
        (int(0.945 * width), int(0.95 * height)),
        max(14, int(height * 0.017)),
        MAGENTA if polarization > 1.0e-8 else CYAN,
        anchor="ra",
    )
    return image


def _add_dashed_direction(
    plotter: pv.Plotter,
    origin: np.ndarray,
    direction: np.ndarray,
    *,
    length: float = 1.05,
    color: str = ICE,
    opacity: float = 0.72,
    radius: float = 0.012,
    segments: int = 5,
) -> None:
    direction = unit(direction)
    for index in range(segments):
        a = length * index / segments
        b = length * (index + 0.58) / segments
        add_segment(
            plotter,
            origin + direction * a,
            origin + direction * b,
            radius,
            color,
            opacity=opacity,
        )


def _gas_cell_event_data(count: int = 22, seed: int = 1947) -> tuple[np.ndarray, np.ndarray, list[np.ndarray], np.ndarray]:
    rng = np.random.default_rng(seed)
    local_directions = sample_sauter_k(
        kinetic_energy(6.0),
        polarization=0.68,
        evpa_rad=math.radians(28.0),
        size=count,
        rng=rng,
    )
    directions = rotate_local_to_lab(
        local_directions,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    path_depths = sample_conditional_interaction_depths(
        0.0,
        2.40,
        optical_depth=0.78,
        size=count,
        rng=rng,
    )
    vertices = np.column_stack(
        (
            rng.uniform(-2.35, 2.35, count),
            rng.uniform(-1.45, 1.45, count),
            1.15 - path_depths,
        )
    )
    tracks: list[np.ndarray] = []
    reconstructed = np.empty(count, dtype=float)
    for i in range(count):
        tracks.append(
            track_polyline(
                vertices[i],
                directions[i],
                rng.uniform(0.78, 1.35),
                rng,
                points=23,
                scatter=0.20,
            )
        )
        true_phi = math.atan2(local_directions[i, 1], local_directions[i, 0])
        reconstructed[i] = true_phi + rng.normal(0.0, math.radians(16.0))
    return vertices, directions, tracks, reconstructed


def gas_cell_frame(
    *,
    size: tuple[int, int] = (1920, 1080),
    orbit: float = 0.0,
    annotate: bool = True,
    camera_zoom: float = 1.0,
) -> np.ndarray:
    angle = -0.95 + orbit
    camera = (11.8 * math.cos(angle), 11.8 * math.sin(angle), 7.1)
    plotter = make_plotter(size, camera_position=camera, focal_point=(0.0, 0.0, -0.05))
    add_starfield(
        plotter,
        rng=np.random.default_rng(77),
        count=100,
        bounds=(-11, 11, -8, 8, -6, 8),
        opacity=0.26,
    )
    bounds = (-3.1, 3.1, -2.05, 2.05, -1.8, 1.8)
    add_mesh(
        plotter,
        pv.Box(bounds=bounds),
        TEAL,
        opacity=0.055,
        smooth=True,
        ambient=0.42,
        specular=0.55,
    )
    add_box_edges(plotter, bounds, CYAN, radius=0.024, opacity=0.66)
    _add_gas_haze(plotter, bounds, seed=832, count=620, opacity=0.09)

    # The physical display convention is top entrance and bottom readout.
    entrance = pv.Box(bounds=(-3.1, 3.1, -2.05, 2.05, 1.80, 1.88))
    add_mesh(plotter, entrance, ICE, opacity=0.11, smooth=True, ambient=0.3, specular=0.8)
    readout = pv.Box(bounds=(-3.1, 3.1, -2.05, 2.05, -1.91, -1.80))
    add_mesh(plotter, readout, INK_2, opacity=0.82, smooth=True, metallic=0.2, roughness=0.25)
    add_readout_grid(
        plotter,
        (-3.0, 3.0, -1.95, 1.95),
        -1.79,
        spacing=0.36,
        color=CYAN,
        opacity=0.32,
        radius=0.005,
    )

    vertices, directions, tracks, reconstructed = _gas_cell_event_data()
    entry_z = 3.4
    for i, (vertex, direction, track, phi_rec) in enumerate(
        zip(vertices, directions, tracks, reconstructed)
    ):
        start = np.array((vertex[0], vertex[1], entry_z))
        add_segment(plotter, start, vertex, 0.010, CYAN, opacity=0.23)
        if i % 4 == 0:
            add_sphere(plotter, start, 0.035, ICE, opacity=0.74, theta_resolution=12, phi_resolution=10)
        add_sphere(plotter, vertex, 0.068, WHITE, opacity=0.94)
        add_sphere(plotter, vertex, 0.15, CYAN, opacity=0.09)
        add_tube(plotter, track, 0.022, AMBER, opacity=0.83)
        add_tube(plotter, track[-5:], 0.034, ORANGE, opacity=0.72)
        add_arrow(
            plotter,
            vertex,
            direction,
            0.44,
            WHITE,
            opacity=0.62,
            shaft_radius=0.010,
        )
        readout_origin = np.array((vertex[0], vertex[1], -1.78))
        rec_direction = np.array((math.cos(phi_rec), -math.sin(phi_rec), 0.0))
        _add_dashed_direction(
            plotter,
            readout_origin,
            rec_direction,
            length=0.80,
            color=TEAL,
            opacity=0.58,
            radius=0.008,
            segments=4,
        )

    # Beam polarization is shown outside the detector and uses the same EVPA
    # convention that seeded all microscopic directions above.
    psi = math.radians(28.0)
    beam_center = np.array((-3.75, -2.25, 2.65))
    direction = rotate_local_to_lab(
        np.array((math.cos(psi), math.sin(psi), 0.0)),
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    add_arrow(plotter, beam_center, direction, 1.55, MAGENTA, shaft_radius=0.018)
    add_arrow(plotter, beam_center, -direction, 1.55, MAGENTA, shaft_radius=0.018)

    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.15, grain=0.003)
    if annotate:
        width, height = size
        image = draw_text(
            image,
            "GAS PIXEL POLARIMETER",
            (int(0.055 * width), int(0.075 * height)),
            max(15, int(height * 0.019)),
            CYAN,
            weight="medium",
            tracking=max(1, int(height / 520)),
        )
        image = draw_text(
            image,
            "true emission  →  scattered track  →  reconstructed azimuth",
            (int(0.055 * width), int(0.116 * height)),
            max(24, int(height * 0.031)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            "transparent gas volume",
            (int(0.055 * width), int(0.91 * height)),
            max(15, int(height * 0.019)),
            MUTED,
        )
        image = draw_text(
            image,
            "top entrance  ↓  ·  bottom pixel readout",
            (int(0.945 * width), int(0.91 * height)),
            max(15, int(height * 0.019)),
            TEAL,
            anchor="ra",
        )
    return image


@dataclass(frozen=True)
class AccumulationData:
    phis: np.ndarray
    true_phis: np.ndarray
    track_paths: tuple[np.ndarray, ...]


def make_accumulation_data(count: int = 2000, seed: int = 1129) -> AccumulationData:
    rng = np.random.default_rng(seed)
    true_directions = sample_sauter_k(
        kinetic_energy(ACCUMULATION_PHOTON_ENERGY_KEV),
        polarization=ACCUMULATION_POLARIZATION,
        evpa_rad=ACCUMULATION_EVPA_RAD,
        size=count,
        rng=rng,
    )
    true_phis = np.mod(np.arctan2(true_directions[:, 1], true_directions[:, 0]), 2.0 * np.pi)
    response_sigma = gaussian_angular_resolution_sigma(
        kinetic_energy(ACCUMULATION_PHOTON_ENERGY_KEV),
        ACCUMULATION_MU100,
    )
    phis = smear_axial_azimuths(true_phis, response_sigma, rng)
    paths: list[np.ndarray] = []
    for phi in true_phis:
        origin = np.array((-4.2, rng.uniform(-0.18, 0.18), rng.uniform(-1.25, 1.25)))
        direction = np.array((math.cos(phi), rng.normal(0.0, 0.06), math.sin(phi)))
        path = track_polyline(
            origin,
            direction,
            rng.uniform(0.48, 0.92),
            rng,
            points=16,
            scatter=0.18,
        )
        paths.append(path)
    return AccumulationData(phis=phis, true_phis=true_phis, track_paths=tuple(paths))


@lru_cache(maxsize=1)
def _accumulation_response_summary() -> tuple[float, float]:
    kinetic = kinetic_energy(ACCUMULATION_PHOTON_ENERGY_KEV)
    intrinsic = sauter_intrinsic_analyzing_power(kinetic)
    sigma = gaussian_angular_resolution_sigma(kinetic, ACCUMULATION_MU100)
    return intrinsic, sigma


def _running_observed_ring(
    phis: np.ndarray,
    center: np.ndarray,
    base_radius: float,
    *,
    bins: int = 54,
) -> np.ndarray:
    counts, edges = np.histogram(phis, bins=bins, range=(0.0, 2.0 * np.pi))
    smooth = gaussian_filter1d(counts.astype(float), sigma=1.05, mode="wrap")
    mean = max(float(np.mean(smooth)), 1.0e-9)
    relative = np.clip(smooth / mean - 1.0, -0.72, 1.15)
    phi = 0.5 * (edges[:-1] + edges[1:])
    radius = base_radius * (1.0 + 0.31 * relative)
    phi = np.concatenate((phi, [phi[0] + 2.0 * np.pi]))
    radius = np.concatenate((radius, [radius[0]]))
    return np.column_stack(
        (
            center[0] + radius * np.cos(phi),
            np.full_like(phi, center[1]),
            center[2] + radius * np.sin(phi),
        )
    )


def _resolve_accumulation_event_count(
    progress: float,
    total_event_count: int,
    visible_event_count: int | None = None,
) -> int:
    """Resolve the visible prefix without coupling an explicit count to easing."""

    if total_event_count < 1:
        raise ValueError("accumulation data must contain at least one event")
    if visible_event_count is not None:
        if isinstance(visible_event_count, bool) or not isinstance(
            visible_event_count, Integral
        ):
            raise TypeError("visible_event_count must be an integer or None")
        count = int(visible_event_count)
        if not 1 <= count <= total_event_count:
            raise ValueError(
                f"visible_event_count must be in [1, {total_event_count}]"
            )
        return count

    progress = float(np.clip(progress, 0.0, 1.0))
    if progress < 0.52:
        return 1 + int(39 * ease(progress / 0.52))
    return 40 + int(
        (total_event_count - 40) * ease((progress - 0.52) / 0.48)
    )


def stable_reconstructed_stroke_indices(
    visible_event_count: int,
    total_event_count: int,
    *,
    limit: int = 135,
    dense_prefix: int = 40,
) -> np.ndarray:
    """Return a fixed, nested subset of reconstructed-event indices."""

    if not 0 <= visible_event_count <= total_event_count:
        raise ValueError("visible_event_count must be within the event collection")
    if total_event_count < 1:
        raise ValueError("total_event_count must be positive")
    if limit < 1:
        raise ValueError("limit must be positive")
    if dense_prefix < 0:
        raise ValueError("dense_prefix must be non-negative")

    if total_event_count <= limit:
        selected = np.arange(total_event_count, dtype=int)
    else:
        prefix_count = min(dense_prefix, limit)
        prefix = np.arange(prefix_count, dtype=int)
        remaining = limit - prefix_count
        tail = np.linspace(
            prefix_count,
            total_event_count - 1,
            num=remaining,
            dtype=int,
        )
        selected = np.concatenate((prefix, tail))
    return selected[selected < visible_event_count]


def _accumulation_inference_opacity(visible_event_count: int) -> float:
    """Fade the existing inference artwork in without changing its values."""

    phase = (
        visible_event_count - ACCUMULATION_INFERENCE_START_COUNT
    ) / (
        ACCUMULATION_INFERENCE_FULL_COUNT
        - ACCUMULATION_INFERENCE_START_COUNT
    )
    return ease(phase)


def accumulation_frame(
    progress: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    data: AccumulationData | None = None,
    visible_event_count: int | None = None,
    annotate: bool = True,
    portrait: bool = False,
) -> np.ndarray:
    data = make_accumulation_data() if data is None else data
    progress = float(np.clip(progress, 0.0, 1.0))
    count = _resolve_accumulation_event_count(
        progress,
        len(data.phis),
        visible_event_count,
    )
    count = int(np.clip(count, 1, len(data.phis)))

    camera = (0.0, -17.8, 3.9 - 0.9 * ease(progress))
    plotter = make_plotter(size, camera_position=camera, focal_point=(0.0, 0.0, 0.0))
    add_starfield(
        plotter,
        rng=np.random.default_rng(219),
        count=85,
        bounds=(-10, 10, -1.0, 5.0, -5, 5),
        opacity=0.22,
    )

    # The left-hand gas volume retains only recent tracks so the display stays
    # legible while N continues into the statistical regime.
    before_tracks = set(plotter.actors)
    detector_bounds = (-5.65, -2.65, -0.48, 0.48, -1.85, 1.85)
    add_mesh(plotter, pv.Box(bounds=detector_bounds), TEAL, opacity=0.035, ambient=0.4, specular=0.4)
    add_box_edges(plotter, detector_bounds, CYAN, radius=0.014, opacity=0.34)
    recent_start = max(0, count - 24)
    for index in range(recent_start, count):
        age = (count - 1 - index) / 24.0
        alpha = 0.82 * (1.0 - 0.62 * age)
        path = data.track_paths[index]
        add_sphere(plotter, path[0], 0.045, WHITE, opacity=alpha)
        add_tube(plotter, path, 0.017, AMBER, opacity=alpha)

    # A fixed subset contributes axial strokes. At small N each event remains
    # distinct; later strokes only appear and never get replaced as N changes.
    track_actors = set(plotter.actors) - before_tracks
    before_reconstruction = set(plotter.actors)
    reconstruction_center = np.array((-0.75, 0.0, 0.0))
    shown = stable_reconstructed_stroke_indices(count, len(data.phis))
    for index in shown:
        phi = float(data.phis[index])
        direction = np.array((math.cos(phi), 0.0, math.sin(phi)))
        radius = 0.72 + 0.46 * ((index * 0.61803398875) % 1.0)
        origin = reconstruction_center + direction * radius
        tangent = np.array((-math.sin(phi), 0.0, math.cos(phi)))
        add_segment(
            plotter,
            origin - 0.085 * tangent,
            origin + 0.085 * tangent,
            0.011,
            ICE,
            opacity=0.28 if count > 120 else 0.58,
        )
    add_ring(plotter, reconstruction_center, 1.04, (0.0, 1.0, 0.0), CYAN, tube_radius=0.012, opacity=0.24)

    reconstruction_actors = set(plotter.actors) - before_reconstruction
    before_modulation = set(plotter.actors)
    modulation_center = np.array((3.65, 0.0, 0.0))
    observed = _running_observed_ring(data.phis[:count], modulation_center, 1.38)
    add_tube(plotter, observed, 0.037, AMBER, opacity=0.83)
    add_ring(plotter, modulation_center, 1.38, (0.0, 1.0, 0.0), MUTED, tube_radius=0.010, opacity=0.20)

    q_hat = 2.0 * float(np.mean(np.cos(2.0 * data.phis[:count])))
    u_hat = 2.0 * float(np.mean(np.sin(2.0 * data.phis[:count])))
    fit_amplitude = min(math.hypot(q_hat, u_hat), 0.95)
    fit_evpa = 0.5 * math.atan2(u_hat, q_hat)
    inference_opacity = _accumulation_inference_opacity(count)
    if inference_opacity > 0.0:
        fitted = modulation_ring_points(
            modulation_center,
            1.38,
            fit_amplitude,
            fit_evpa,
            plane="xz",
            scale=0.31,
        )
        add_tube(
            plotter,
            fitted,
            0.018,
            CYAN,
            opacity=0.86 * inference_opacity,
        )
        evpa_direction = np.array((math.cos(fit_evpa), 0.0, math.sin(fit_evpa)))
        add_arrow(
            plotter,
            modulation_center,
            evpa_direction,
            1.85,
            MAGENTA,
            opacity=0.80 * inference_opacity,
            shaft_radius=0.013,
        )
        add_arrow(
            plotter,
            modulation_center,
            -evpa_direction,
            1.85,
            MAGENTA,
            opacity=0.80 * inference_opacity,
            shaft_radius=0.013,
        )

    modulation_actors = set(plotter.actors) - before_modulation
    before_bridges = set(plotter.actors)

    # Fine luminous bridges make this a single spatial story, not boxed panels.
    _add_dashed_direction(
        plotter,
        np.array((-2.42, 0.0, 0.0)),
        np.array((1.0, 0.0, 0.0)),
        length=0.62,
        color=CYAN,
        opacity=0.32,
        radius=0.008,
        segments=4,
    )
    _add_dashed_direction(
        plotter,
        np.array((0.72, 0.0, 0.0)),
        np.array((1.0, 0.0, 0.0)),
        length=1.02,
        color=CYAN,
        opacity=0.32,
        radius=0.008,
        segments=5,
    )

    if portrait:
        # Recompose the same actors and samples into two tiers; no video crop.
        for names, offset in (
            (track_actors, (2.1, 0.0, 2.1)),
            (reconstruction_actors, (2.75, 0.0, 2.1)),
            (modulation_actors, (-3.65, 0.0, -2.1)),
        ):
            for key in names:
                plotter.actors[key].SetPosition(*offset)
        for key in set(plotter.actors) - before_bridges:
            plotter.actors[key].SetVisibility(False)
        plotter.camera.position = (0.0, -25.0, 4.0)
        plotter.camera.focal_point = (0.0, 0.0, 0.0)
        plotter.camera.parallel_projection = True
        plotter.camera.parallel_scale = 4.6
        return render_image(plotter, glow=1.12, grain=0.003)

    image = render_image(plotter, glow=1.12, grain=0.003)
    if annotate:
        width, height = size
        intrinsic, response_sigma = _accumulation_response_summary()
        title_y = int(0.078 * height)
        label_size = max(13, int(height * 0.016))
        image = draw_text(image, "EVENT TRACKS", (int(0.19 * width), title_y), label_size, CYAN, anchor="ma", tracking=2)
        image = draw_text(image, "RECONSTRUCTED φ", (int(0.455 * width), title_y), label_size, CYAN, anchor="ma", tracking=2)
        image = draw_text(image, "MODULATION + φ HISTOGRAM", (int(0.785 * width), title_y), label_size, CYAN, anchor="ma", tracking=2)
        image = draw_text(
            image,
            "100% POLARIZED INPUT  ·  POLARIZATION STILL EMERGES STATISTICALLY",
            (int(0.055 * width), int(0.805 * height)),
            max(13, int(height * 0.016)),
            MAGENTA,
            weight="medium",
            tracking=max(1, int(height / 620)),
        )
        image = draw_text(
            image,
            f"N = {count:,}",
            (int(0.055 * width), int(0.865 * height)),
            max(31, int(height * 0.045)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            f"intrinsic Sauter Ā = {intrinsic:.5f} ≈ fully modulated",
            (int(0.055 * width), int(0.915 * height)),
            max(14, int(height * 0.018)),
            MUTED,
        )
        image = draw_text(
            image,
            f"angular blur σφ = {math.degrees(response_sigma):.1f}°  →  μ₁₀₀ = {ACCUMULATION_MU100:.2f}",
            (int(0.055 * width), int(0.943 * height)),
            max(14, int(height * 0.018)),
            CYAN,
            alpha=int(round(255 * inference_opacity)),
        )
        image = draw_text(
            image,
            "48% modulated + 52% response-equivalent pedestal",
            (int(0.055 * width), int(0.971 * height)),
            max(13, int(height * 0.016)),
            VIOLET,
            alpha=int(round(255 * inference_opacity)),
        )
    width, height = size
    histogram_bottom = int(0.955 * height)
    histogram_height = max(int(0.265 * height), 180)
    histogram_box = (
        int(0.555 * width),
        histogram_bottom - histogram_height,
        int(0.950 * width),
        histogram_bottom,
    )
    image = composite_azimuth_histogram_overlay(
        image,
        data.phis,
        box=histogram_box,
        progress=count / len(data.phis),
        bins=24,
        explain_angular_response=True,
        response_amplitude=ACCUMULATION_MU100,
        response_evpa_rad=ACCUMULATION_EVPA_RAD,
        inference_opacity=inference_opacity,
        panel_alpha=184,
        supersample=2,
    )
    return image


def _add_modulation_events(
    plotter: pv.Plotter,
    phis: np.ndarray,
    *,
    center: np.ndarray,
    radius: float,
    seed: int = 902,
) -> None:
    index = np.arange(len(phis), dtype=float)
    jitter = 0.78 + 0.44 * np.mod(index * 0.754877666, 1.0)
    depth = 0.18 * np.sin(index * 2.39996323)
    points = np.column_stack(
        (
            center[0] + radius * jitter * np.cos(phis),
            center[1] + depth,
            center[2] + radius * jitter * np.sin(phis),
        )
    )
    cloud = pv.PolyData(points)
    plotter.add_mesh(
        cloud,
        color=AMBER,
        opacity=0.37,
        point_size=5.0,
        render_points_as_spheres=True,
        emissive=True,
    )


def modulation_angle_frame(
    progress: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    annotate: bool = True,
    camera_zoom: float = 1.0,
) -> np.ndarray:
    progress = float(np.clip(progress, 0.0, 1.0))
    psi = math.pi * ease(progress)
    polarization = 0.72
    mu100 = 0.52
    amplitude = polarization * mu100
    base = sample_reconstructed_azimuths(
        polarization,
        0.0,
        mu100,
        520,
        sampling="stratified",
    )
    phis = np.mod(base + psi, 2.0 * np.pi)
    plotter = make_plotter(size, camera_position=(0.0, -13.8, 2.7), focal_point=(0.0, 0.0, 0.0))
    add_starfield(
        plotter,
        rng=np.random.default_rng(53),
        count=95,
        bounds=(-8, 8, -1, 5, -5, 5),
        opacity=0.22,
    )
    center = np.zeros(3)
    _add_modulation_events(plotter, phis, center=center, radius=2.75)
    add_ring(plotter, center, 2.75, (0.0, 1.0, 0.0), MUTED, tube_radius=0.012, opacity=0.22)
    curve = modulation_ring_points(center, 2.75, amplitude, psi, plane="xz", scale=0.34)
    add_tube(plotter, curve, 0.052, CYAN, opacity=0.88)
    direction = np.array((math.cos(psi), 0.0, math.sin(psi)))
    add_arrow(plotter, center, direction, 3.45, MAGENTA, opacity=0.94, shaft_radius=0.020)
    add_arrow(plotter, center, -direction, 3.45, MAGENTA, opacity=0.94, shaft_radius=0.020)
    add_sphere(plotter, center, 0.10, WHITE, opacity=0.98)
    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.18, grain=0.003)
    if annotate:
        width, height = size
        image = draw_text(
            image,
            "POLARIZATION ANGLE",
            (int(0.055 * width), int(0.078 * height)),
            max(15, int(height * 0.019)),
            CYAN,
            weight="medium",
            tracking=max(1, int(height / 520)),
        )
        image = draw_text(
            image,
            f"ψ  {math.degrees(psi):03.0f}°",
            (int(0.055 * width), int(0.14 * height)),
            max(36, int(height * 0.057)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            "modulation phase follows EVPA",
            (int(0.945 * width), int(0.91 * height)),
            max(16, int(height * 0.021)),
            MUTED,
            anchor="ra",
        )
    return image


def modulation_degree_frame(
    progress: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    annotate: bool = True,
    camera_zoom: float = 1.0,
) -> np.ndarray:
    progress = float(np.clip(progress, 0.0, 1.0))
    polarization = ease(progress)
    psi = math.radians(28.0)
    mu100 = 0.52
    amplitude = polarization * mu100
    phis = sample_reconstructed_azimuths(
        polarization,
        psi,
        mu100,
        520,
        sampling="stratified",
    )
    plotter = make_plotter(size, camera_position=(0.0, -13.8, 2.7), focal_point=(0.0, 0.0, 0.0))
    add_starfield(
        plotter,
        rng=np.random.default_rng(53),
        count=95,
        bounds=(-8, 8, -1, 5, -5, 5),
        opacity=0.22,
    )
    center = np.zeros(3)
    _add_modulation_events(plotter, phis, center=center, radius=2.75)
    add_ring(plotter, center, 2.75, (0.0, 1.0, 0.0), MUTED, tube_radius=0.012, opacity=0.22)
    curve = modulation_ring_points(center, 2.75, amplitude, psi, plane="xz", scale=0.34)
    add_tube(plotter, curve, 0.052, CYAN, opacity=0.88)
    direction = np.array((math.cos(psi), 0.0, math.sin(psi)))
    axis_opacity = 0.90 * polarization
    if axis_opacity > 1.0e-4:
        add_arrow(plotter, center, direction, 3.35, MAGENTA, opacity=axis_opacity, shaft_radius=0.018)
        add_arrow(plotter, center, -direction, 3.35, MAGENTA, opacity=axis_opacity, shaft_radius=0.018)
    add_sphere(plotter, center, 0.10, WHITE, opacity=0.98)
    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.18, grain=0.003)
    if annotate:
        width, height = size
        image = draw_text(
            image,
            "POLARIZATION DEGREE",
            (int(0.055 * width), int(0.078 * height)),
            max(15, int(height * 0.019)),
            CYAN,
            weight="medium",
            tracking=max(1, int(height / 520)),
        )
        image = draw_text(
            image,
            f"Pₗ  {polarization * 100:03.0f}%",
            (int(0.055 * width), int(0.14 * height)),
            max(36, int(height * 0.057)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            "amplitude = μ₁₀₀ × Pₗ",
            (int(0.945 * width), int(0.91 * height)),
            max(16, int(height * 0.021)),
            MUTED,
            anchor="ra",
        )
    return image


def _add_astronomical_source(plotter: pv.Plotter, center: np.ndarray, rng: np.random.Generator) -> None:
    add_sphere(plotter, center, 0.22, WHITE, opacity=1.0)
    add_sphere(plotter, center, 0.48, AMBER, opacity=0.14)
    add_sphere(plotter, center, 0.82, MAGENTA, opacity=0.045)
    normal = unit((0.10, 0.32, 1.0))
    for radius, color, alpha, width in (
        (0.58, WHITE, 0.78, 0.025),
        (0.82, AMBER, 0.78, 0.035),
        (1.12, MAGENTA, 0.55, 0.045),
        (1.43, VIOLET, 0.32, 0.035),
    ):
        add_ring(plotter, center, radius, normal, color, tube_radius=width, opacity=alpha, resolution=160)
    add_tube(
        plotter,
        np.vstack((center - normal * 2.3, center, center + normal * 2.3)),
        0.045,
        CYAN,
        opacity=0.42,
    )
    halo = rng.normal(size=(380, 3))
    halo[:, 0] *= 1.15
    halo[:, 1] *= 0.55
    halo[:, 2] *= 0.75
    halo = center + halo
    cloud = pv.PolyData(halo)
    plotter.add_mesh(
        cloud,
        color=VIOLET,
        opacity=0.13,
        point_size=4.5,
        render_points_as_spheres=True,
        emissive=True,
    )


def hero_frame(
    *,
    size: tuple[int, int] = (3840, 2160),
    annotate: bool = True,
) -> np.ndarray:
    rng = np.random.default_rng(20260825)
    plotter = make_plotter(
        size,
        camera_position=(0.2, -25.5, 4.8),
        focal_point=(0.0, 0.0, 0.45),
        camera_up=(0.0, 0.0, 1.0),
    )
    plotter.camera.view_angle = 32.0
    add_starfield(
        plotter,
        rng=np.random.default_rng(991),
        count=150,
        bounds=(-12, 12, -1.5, 8, -6, 7.5),
        opacity=0.34,
    )

    # The source, entrance window, interaction volume, and readout now share
    # the same literal top-to-bottom laboratory convention as the other scenes.
    source = np.array((-2.65, 0.45, 4.75))
    _add_astronomical_source(plotter, source, rng)

    detector_bounds = (-4.05, -1.15, -1.30, 1.30, -1.42, 1.42)
    add_mesh(
        plotter,
        pv.Box(bounds=detector_bounds),
        TEAL,
        opacity=0.045,
        ambient=0.42,
        specular=0.64,
    )
    add_box_edges(plotter, detector_bounds, CYAN, radius=0.022, opacity=0.72)
    _add_gas_haze(plotter, detector_bounds, seed=708, count=440, opacity=0.095)
    entrance = pv.Box(bounds=(-4.05, -1.15, -1.30, 1.30, 1.42, 1.51))
    add_mesh(plotter, entrance, ICE, opacity=0.11, ambient=0.32, specular=0.72)
    readout = pv.Box(bounds=(-4.05, -1.15, -1.30, 1.30, -1.54, -1.42))
    add_mesh(plotter, readout, INK_2, opacity=0.80, ambient=0.22, specular=0.6)
    add_readout_grid(
        plotter,
        (-3.96, -1.24, -1.22, 1.22),
        -1.405,
        spacing=0.27,
        color=CYAN,
        opacity=0.30,
        radius=0.0045,
    )

    event_count = 15
    hero_evpa = math.radians(27.0)
    local_directions = sample_sauter_k(
        kinetic_energy(6.0),
        polarization=0.74,
        evpa_rad=hero_evpa,
        size=event_count,
        rng=rng,
    )
    lab_directions = rotate_local_to_lab(
        local_directions,
        photon_direction=LAB_PHOTON_DIRECTION,
        transverse_reference=LAB_TRANSVERSE_REFERENCE,
    )
    hero_depths = sample_conditional_interaction_depths(
        0.0,
        2.35,
        optical_depth=0.82,
        size=event_count,
        rng=rng,
    )
    vertices = np.column_stack(
        (
            rng.uniform(-3.72, -1.48, event_count),
            rng.uniform(-0.95, 0.95, event_count),
            1.14 - hero_depths,
        )
    )
    for i, (vertex, direction) in enumerate(zip(vertices, lab_directions)):
        start = np.array((vertex[0], vertex[1], 3.20))
        add_segment(plotter, start, vertex, 0.010, CYAN, opacity=0.24)
        if i in (1, 5, 9, 13):
            add_sphere(plotter, start, 0.046, ICE, opacity=0.88, theta_resolution=12, phi_resolution=10)
        add_sphere(plotter, vertex, 0.062, WHITE, opacity=0.98)
        add_sphere(plotter, vertex, 0.15, CYAN, opacity=0.08)
        track = track_polyline(
            vertex,
            direction,
            rng.uniform(0.70, 1.18),
            rng,
            points=22,
            scatter=0.19,
        )
        add_tube(plotter, track, 0.019, AMBER, opacity=0.82)
        add_tube(plotter, track[-5:], 0.030, ORANGE, opacity=0.70)
        add_arrow(
            plotter,
            vertex,
            direction,
            0.36,
            WHITE,
            opacity=0.58,
            shaft_radius=0.008,
        )

    # A planar electric-field packet keeps the beam's linear polarization
    # explicit while the photon packet descends toward the entrance window.
    hero_evpa_lab = rotate_local_to_lab(
        np.array((math.cos(hero_evpa), math.sin(hero_evpa), 0.0)),
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    add_segment(plotter, (-2.65, 0.0, 3.85), (-2.65, 0.0, 1.45), 0.018, ICE, opacity=0.68)
    for z in np.linspace(1.78, 3.58, 6):
        center = np.array((-2.65, 0.0, z))
        half = 0.28 + 0.11 * math.sin((z - 1.7) * 2.1) ** 2
        add_segment(
            plotter,
            center - hero_evpa_lab * half,
            center + hero_evpa_lab * half,
            0.018,
            MAGENTA,
            opacity=0.76,
        )

    # Detector events dissolve into reconstructed angles before the modulation
    # pattern is drawn, making the statistical inference spatially continuous.
    ring_center = np.array((4.45, 0.0, 0.05))
    psi = hero_evpa
    polarization = 0.74
    mu100 = 0.52
    reconstructed = sample_reconstructed_azimuths(
        polarization,
        psi,
        mu100,
        460,
        sampling="stratified",
    )
    _add_modulation_events(plotter, reconstructed, center=ring_center, radius=1.55)
    add_ring(plotter, ring_center, 1.55, (0.0, 1.0, 0.0), MUTED, tube_radius=0.010, opacity=0.18)
    modulation = modulation_ring_points(
        ring_center,
        1.55,
        polarization * mu100,
        psi,
        plane="xz",
        scale=0.50,
    )
    add_tube(plotter, modulation, 0.046, CYAN, opacity=0.92)
    evpa = np.array((math.cos(psi), 0.0, math.sin(psi)))
    add_arrow(plotter, ring_center, evpa, 2.08, MAGENTA, opacity=0.95, shaft_radius=0.018)
    add_arrow(plotter, ring_center, -evpa, 2.08, MAGENTA, opacity=0.95, shaft_radius=0.018)
    add_sphere(plotter, ring_center, 0.085, WHITE, opacity=1.0)

    for index, z in enumerate(np.linspace(-0.92, 0.92, 7)):
        start = np.array((-1.00, 0.04 * (-1) ** index, -1.33 + 0.10 * index))
        middle = np.array((1.45, -0.08, z))
        angle = reconstructed[index * 41]
        end = ring_center + np.array((1.23 * math.cos(angle), 0.0, 1.23 * math.sin(angle)))
        add_tube(plotter, np.vstack((start, middle, end)), 0.010, AMBER, opacity=0.25)

    image = render_image(plotter, glow=1.22, grain=0.0025)
    if annotate:
        width, height = size
        label_y = int(0.075 * height)
        label_size = max(18, int(height * 0.017))
        image = draw_text(image, "ASTRONOMICAL POLARIZED X-RAYS", (int(0.35 * width), label_y), label_size, CYAN, anchor="ma", tracking=3, weight="medium")
        image = draw_text(image, "AZIMUTHAL MODULATION", (int(0.80 * width), label_y), label_size, CYAN, anchor="ma", tracking=3, weight="medium")
        image = draw_text(
            image,
            "GAS DETECTOR  ·  TOP ENTRY  ↓  BOTTOM READOUT",
            (int(0.35 * width), int(0.115 * height)),
            max(14, int(height * 0.015)),
            TEAL,
            anchor="ma",
            tracking=2,
        )
        image = draw_text(
            image,
            "one photon makes a track  ·  many tracks reveal polarization",
            (int(0.5 * width), int(0.925 * height)),
            max(24, int(height * 0.026)),
            WHITE,
            anchor="ma",
            weight="medium",
        )
        image = draw_text(
            image,
            "PHOTON  ↓  ABSORPTION  ↓  TRACK",
            (int(0.34 * width), int(0.865 * height)),
            max(15, int(height * 0.015)),
            MUTED,
            anchor="ma",
            tracking=2,
        )
        image = draw_text(
            image,
            "RECONSTRUCTED φ  →",
            (int(0.56 * width), int(0.865 * height)),
            max(15, int(height * 0.015)),
            MUTED,
            anchor="ma",
            tracking=2,
        )
        image = draw_text(
            image,
            "PHASE  ·  AMPLITUDE",
            (int(0.82 * width), int(0.865 * height)),
            max(15, int(height * 0.015)),
            MUTED,
            anchor="ma",
            tracking=2,
        )
    return image


@dataclass(frozen=True)
class InteractionEvent:
    vertex: np.ndarray
    direction: np.ndarray
    track: np.ndarray
    start_time: float


def make_interaction_events(count: int = 18, seed: int = 830) -> list[InteractionEvent]:
    rng = np.random.default_rng(seed)
    local_directions = sample_sauter_k(
        kinetic_energy(6.0),
        polarization=0.78,
        evpa_rad=math.radians(24.0),
        size=count,
        rng=rng,
    )
    directions = rotate_local_to_lab(
        local_directions,
        LAB_PHOTON_DIRECTION,
        LAB_TRANSVERSE_REFERENCE,
    )
    x = rng.uniform(-2.7, 2.7, count)
    y = rng.uniform(-1.65, 1.65, count)
    path_depths = sample_conditional_interaction_depths(
        0.0,
        3.6,
        optical_depth=1.15,
        size=count,
        rng=rng,
    )
    depths = 1.8 - path_depths
    timings = np.concatenate(
        (
            np.array((0.09, 0.27, 0.45)),
            np.linspace(0.56, 0.90, max(count - 3, 0)),
        )
    )[:count]
    events: list[InteractionEvent] = []
    for i in range(count):
        vertex = np.array((x[i], y[i], depths[i]))
        track = track_polyline(
            vertex,
            directions[i],
            rng.uniform(1.15, 2.0),
            rng,
            points=27,
            scatter=0.22,
        )
        events.append(InteractionEvent(vertex, directions[i], track, float(timings[i])))
    return events


def _add_gas_haze(
    plotter: pv.Plotter,
    bounds: tuple[float, float, float, float, float, float],
    *,
    seed: int,
    count: int,
    opacity: float,
) -> None:
    rng = np.random.default_rng(seed)
    xmin, xmax, ymin, ymax, zmin, zmax = bounds
    points = np.column_stack(
        (
            rng.uniform(xmin, xmax, count),
            rng.uniform(ymin, ymax, count),
            rng.uniform(zmin, zmax, count),
        )
    )
    cloud = pv.PolyData(points)
    plotter.add_mesh(
        cloud,
        color=TEAL,
        opacity=opacity,
        point_size=2.8,
        render_points_as_spheres=True,
        emissive=True,
    )


def photoelectric_interaction_frame(
    progress: float,
    *,
    size: tuple[int, int] = (1920, 1080),
    events: list[InteractionEvent] | None = None,
    annotate: bool = True,
    camera_zoom: float = 1.0,
) -> np.ndarray:
    events = make_interaction_events() if events is None else events
    angle = -0.95 + 0.17 * ease(progress)
    camera = (10.8 * math.cos(angle), 10.8 * math.sin(angle), 6.6)
    plotter = make_plotter(size, camera_position=camera, focal_point=(0.0, 0.0, 0.0))
    bounds = (-3.4, 3.4, -2.2, 2.2, -2.0, 2.0)
    gas = pv.Box(bounds=bounds)
    add_mesh(plotter, gas, TEAL, opacity=0.035, smooth=True, ambient=0.35, specular=0.3)
    add_box_edges(plotter, bounds, CYAN, radius=0.012, opacity=0.18)
    _add_gas_haze(plotter, bounds, seed=431, count=370, opacity=0.095)

    entrance = pv.Box(bounds=(-3.4, 3.4, -2.2, 2.2, 1.94, 2.0))
    add_mesh(plotter, entrance, ICE, opacity=0.08, smooth=True, ambient=0.34, specular=0.72)
    readout = pv.Box(bounds=(-3.4, 3.4, -2.2, 2.2, -2.0, -1.88))
    add_mesh(plotter, readout, INK_2, opacity=0.76, smooth=True, metallic=0.18, roughness=0.26)
    add_readout_grid(
        plotter,
        (-3.3, 3.3, -2.1, 2.1),
        -1.87,
        spacing=0.39,
        color=CYAN,
        opacity=0.22,
        radius=0.0045,
    )

    active_count = 0
    for event in events:
        local = (progress - event.start_time) / 0.105
        entry = event.vertex.copy()
        entry[2] = bounds[5] + 2.8
        if local < -0.85 or local > 3.4:
            continue
        if local < 0.0:
            travel = ease(local + 1.0)
            head = entry * (1.0 - travel) + event.vertex * travel
            add_segment(plotter, entry, head, 0.015, CYAN, opacity=0.55)
            add_sphere(plotter, head, 0.075, ICE, opacity=0.95, theta_resolution=14, phi_resolution=10)
            continue

        active_count += 1
        after = float(local)
        trail_alpha = float(np.clip(1.0 - 0.16 * max(after - 1.6, 0.0), 0.24, 1.0))
        add_segment(plotter, entry, event.vertex, 0.011, CYAN, opacity=0.20 * trail_alpha)
        flash = pulse(after, 0.02, 0.19)
        add_sphere(plotter, event.vertex, 0.095 + 0.21 * flash, WHITE, opacity=0.82 * trail_alpha)
        add_sphere(plotter, event.vertex, 0.22 + 0.32 * flash, CYAN, opacity=0.08 * trail_alpha)
        growth = ease(after / 0.88)
        track = trim_polyline(event.track, growth)
        if len(track) >= 2:
            add_tube(plotter, track, 0.024, AMBER, opacity=0.76 * trail_alpha)
            add_tube(plotter, track[: min(4, len(track))], 0.041, WHITE, opacity=0.56 * trail_alpha)
            add_sphere(plotter, track[-1], 0.045, ORANGE, opacity=0.86 * trail_alpha)
        if after < 1.45:
            add_arrow(
                plotter,
                event.vertex,
                event.direction,
                0.62,
                AMBER,
                opacity=0.70 * trail_alpha,
                shaft_radius=0.014,
            )

    # A faint central sculpture appears only while the first events teach the
    # microscopic interaction, then yields to the accumulated real tracks.
    ghost = float(np.clip(1.0 - (progress - 0.42) / 0.16, 0.0, 1.0))
    if ghost > 0.01:
        add_probability_surface(
            plotter,
            6.0,
            0.78,
            math.radians(24.0),
            center=tuple(events[0].vertex),
            scale=2.0,
            opacity=0.10 * ghost,
            photon_direction=tuple(LAB_PHOTON_DIRECTION),
            transverse_reference=tuple(LAB_TRANSVERSE_REFERENCE),
            contour_count=6,
        )
    plotter.camera.zoom(camera_zoom)
    image = render_image(plotter, glow=1.23, grain=0.003)
    if annotate:
        width, height = size
        image = draw_text(
            image,
            "PHOTOELECTRIC ABSORPTION",
            (int(0.055 * width), int(0.078 * height)),
            max(15, int(height * 0.019)),
            CYAN,
            weight="medium",
            tracking=max(1, int(height / 520)),
        )
        image = draw_text(
            image,
            "photon vanishes  ·  photoelectron begins",
            (int(0.055 * width), int(0.118 * height)),
            max(24, int(height * 0.032)),
            WHITE,
            weight="medium",
        )
        image = draw_text(
            image,
            f"{active_count:02d} sampled interactions",
            (int(0.945 * width), int(0.91 * height)),
            max(16, int(height * 0.021)),
            MUTED,
            anchor="ra",
        )
        image = draw_text(
            image,
            "X-RAY ENTRANCE  ↓  GAS  ↓  READOUT",
            (int(0.945 * width), int(0.085 * height)),
            max(14, int(height * 0.017)),
            TEAL,
            anchor="ra",
            tracking=max(1, int(height / 620)),
        )
    return image
