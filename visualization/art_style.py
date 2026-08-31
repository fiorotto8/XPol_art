"""Shared VTK/Pillow rendering language for the polarimetry artwork.

The module deliberately contains no cross-section equations.  Geometry and
events are supplied by :mod:`xpol_art`; this layer only turns them into light,
surface, depth, and restrained annotation.
"""

from __future__ import annotations

import gc
import math
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter


ROOT = Path(__file__).resolve().parents[1]

INK = "#050816"
INK_2 = "#09142b"
CYAN = "#4de9ff"
ICE = "#b9f7ff"
VIOLET = "#9e78ff"
MAGENTA = "#ff63c3"
AMBER = "#ffc65a"
ORANGE = "#ff7c4d"
TEAL = "#43e6c2"
WHITE = "#f4fbff"
MUTED = "#8294ad"


def _font_path(weight: str = "regular") -> str:
    candidates = {
        "regular": [
            "/usr/share/fonts/truetype/inter-v/Inter-Regular.otf",
            "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ],
        "medium": [
            "/usr/share/fonts/truetype/inter-v/Inter-Medium.otf",
            "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ],
    }
    for candidate in candidates[weight]:
        if Path(candidate).exists():
            return candidate
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


FONT_REGULAR = _font_path("regular")
FONT_MEDIUM = _font_path("medium")


def unit(vector: Sequence[float]) -> np.ndarray:
    vector = np.asarray(vector, dtype=float)
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        raise ValueError("Cannot normalize a zero vector")
    return vector / norm


def ease(t: float) -> float:
    """Quintic smoothstep on [0, 1]."""
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def pulse(t: float, center: float, width: float) -> float:
    return math.exp(-0.5 * ((t - center) / width) ** 2)


def hex_rgb(color: str) -> np.ndarray:
    color = color.lstrip("#")
    return np.array([int(color[i : i + 2], 16) for i in (0, 2, 4)], dtype=float)


def make_plotter(
    size: tuple[int, int],
    *,
    camera_position: Sequence[float],
    focal_point: Sequence[float] = (0.0, 0.0, 0.0),
    camera_up: Sequence[float] = (0.0, 0.0, 1.0),
) -> pv.Plotter:
    plotter = pv.Plotter(off_screen=True, window_size=size, lighting=None)
    plotter.set_background(INK)
    plotter.enable_anti_aliasing("fxaa")
    try:
        plotter.enable_depth_peeling(number_of_peels=8, occlusion_ratio=0.0)
    except Exception:
        pass

    plotter.add_light(
        pv.Light(
            position=(7.0, -9.0, 11.0),
            focal_point=focal_point,
            color="#d8f8ff",
            intensity=1.15,
        )
    )
    plotter.add_light(
        pv.Light(
            position=(-9.0, 4.0, 2.0),
            focal_point=focal_point,
            color="#7568ff",
            intensity=0.75,
        )
    )
    plotter.add_light(
        pv.Light(
            position=(2.0, 8.0, -5.0),
            focal_point=focal_point,
            color="#3de2ce",
            intensity=0.45,
        )
    )
    plotter.camera.position = tuple(camera_position)
    plotter.camera.focal_point = tuple(focal_point)
    plotter.camera.up = tuple(camera_up)
    plotter.camera.view_angle = 34.0
    return plotter


def add_mesh(
    plotter: pv.Plotter,
    mesh: pv.DataSet,
    color: str,
    *,
    opacity: float = 1.0,
    smooth: bool = True,
    metallic: float = 0.0,
    roughness: float = 0.35,
    ambient: float = 0.1,
    specular: float = 0.7,
) -> object:
    kwargs = dict(
        color=color,
        opacity=float(np.clip(opacity, 0.0, 1.0)),
        smooth_shading=smooth,
        ambient=ambient,
        diffuse=0.78,
        specular=specular,
        specular_power=35,
    )
    if opacity >= 0.995:
        kwargs.update(pbr=True, metallic=metallic, roughness=roughness)
    return plotter.add_mesh(mesh, **kwargs)


def add_sphere(
    plotter: pv.Plotter,
    center: Sequence[float],
    radius: float,
    color: str,
    *,
    opacity: float = 1.0,
    theta_resolution: int = 32,
    phi_resolution: int = 24,
) -> object:
    return add_mesh(
        plotter,
        pv.Sphere(
            radius=radius,
            center=center,
            theta_resolution=theta_resolution,
            phi_resolution=phi_resolution,
        ),
        color,
        opacity=opacity,
        metallic=0.05,
        roughness=0.22,
        ambient=0.28,
        specular=0.9,
    )


def add_tube(
    plotter: pv.Plotter,
    points: np.ndarray | Sequence[Sequence[float]],
    radius: float,
    color: str,
    *,
    opacity: float = 1.0,
    n_sides: int = 10,
) -> object | None:
    points = np.asarray(points, dtype=float)
    if len(points) < 2 or np.allclose(points[0], points[-1]):
        if len(points) < 3:
            return None
    closed = len(points) >= 3 and np.linalg.norm(points[0] - points[-1]) < 1.0e-7
    if closed:
        curve = pv.lines_from_points(points[:-1], close=True)
    else:
        curve = pv.Spline(points, max(len(points) * 3, 12))
    mesh = curve.tube(radius=radius, n_sides=n_sides)
    return add_mesh(
        plotter,
        mesh,
        color,
        opacity=opacity,
        metallic=0.0,
        roughness=0.28,
        ambient=0.32,
        specular=0.85,
    )


def add_segment(
    plotter: pv.Plotter,
    start: Sequence[float],
    end: Sequence[float],
    radius: float,
    color: str,
    *,
    opacity: float = 1.0,
) -> object | None:
    return add_tube(plotter, np.vstack([start, end]), radius, color, opacity=opacity)


def add_arrow(
    plotter: pv.Plotter,
    start: Sequence[float],
    direction: Sequence[float],
    length: float,
    color: str,
    *,
    opacity: float = 1.0,
    shaft_radius: float = 0.025,
) -> object:
    direction = unit(direction)
    mesh = pv.Arrow(
        start=start,
        direction=direction,
        scale=length,
        shaft_radius=shaft_radius,
        tip_radius=shaft_radius * 2.5,
        tip_length=0.18,
        shaft_resolution=16,
        tip_resolution=20,
    )
    return add_mesh(
        plotter,
        mesh,
        color,
        opacity=opacity,
        metallic=0.05,
        roughness=0.25,
        ambient=0.34,
        specular=0.9,
    )


def add_ring(
    plotter: pv.Plotter,
    center: Sequence[float],
    radius: float,
    normal: Sequence[float],
    color: str,
    *,
    tube_radius: float = 0.018,
    opacity: float = 1.0,
    resolution: int = 180,
) -> object:
    normal = unit(normal)
    helper = np.array((0.0, 0.0, 1.0))
    if abs(float(np.dot(normal, helper))) > 0.9:
        helper = np.array((0.0, 1.0, 0.0))
    e1 = unit(np.cross(normal, helper))
    e2 = np.cross(normal, e1)
    angles = np.linspace(0.0, 2.0 * np.pi, resolution, endpoint=True)
    points = (
        np.asarray(center)[None, :]
        + radius * np.cos(angles)[:, None] * e1[None, :]
        + radius * np.sin(angles)[:, None] * e2[None, :]
    )
    return add_tube(plotter, points, tube_radius, color, opacity=opacity)


def add_box_edges(
    plotter: pv.Plotter,
    bounds: Sequence[float],
    color: str,
    *,
    radius: float = 0.022,
    opacity: float = 0.75,
) -> None:
    xmin, xmax, ymin, ymax, zmin, zmax = map(float, bounds)
    vertices = np.array(
        [
            (xmin, ymin, zmin),
            (xmax, ymin, zmin),
            (xmax, ymax, zmin),
            (xmin, ymax, zmin),
            (xmin, ymin, zmax),
            (xmax, ymin, zmax),
            (xmax, ymax, zmax),
            (xmin, ymax, zmax),
        ]
    )
    edges = (
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 0),
        (4, 5),
        (5, 6),
        (6, 7),
        (7, 4),
        (0, 4),
        (1, 5),
        (2, 6),
        (3, 7),
    )
    for i, j in edges:
        add_segment(plotter, vertices[i], vertices[j], radius, color, opacity=opacity)


def add_readout_grid(
    plotter: pv.Plotter,
    bounds: Sequence[float],
    z: float,
    *,
    spacing: float = 0.42,
    color: str = CYAN,
    opacity: float = 0.24,
    radius: float = 0.006,
) -> None:
    xmin, xmax, ymin, ymax = map(float, bounds)
    for x in np.arange(xmin, xmax + spacing * 0.5, spacing):
        add_segment(plotter, (x, ymin, z), (x, ymax, z), radius, color, opacity=opacity)
    for y in np.arange(ymin, ymax + spacing * 0.5, spacing):
        add_segment(plotter, (xmin, y, z), (xmax, y, z), radius, color, opacity=opacity)


def add_starfield(
    plotter: pv.Plotter,
    *,
    rng: np.random.Generator,
    count: int = 90,
    bounds: tuple[float, float, float, float, float, float] = (-12, 12, -2, 8, -6, 8),
    opacity: float = 0.65,
) -> None:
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
        color=ICE,
        opacity=opacity,
        point_size=3.2,
        render_points_as_spheres=True,
        emissive=True,
    )


def track_polyline(
    vertex: Sequence[float],
    direction: Sequence[float],
    length: float,
    rng: np.random.Generator,
    *,
    points: int = 26,
    scatter: float = 0.24,
) -> np.ndarray:
    """Stylized gas track whose first tangent is the supplied physical direction."""
    vertex = np.asarray(vertex, dtype=float)
    tangent = unit(direction)
    helper = np.array((0.0, 0.0, 1.0))
    if abs(float(np.dot(tangent, helper))) > 0.85:
        helper = np.array((0.0, 1.0, 0.0))
    e1 = unit(np.cross(tangent, helper))
    e2 = np.cross(tangent, e1)
    ds = length / (points - 1)
    positions = [vertex.copy()]
    velocity = tangent.copy()
    for i in range(1, points):
        maturity = i / (points - 1)
        if i > 1:
            kick = rng.normal(0.0, scatter * (0.16 + 1.35 * maturity), 2)
            velocity = unit(velocity + kick[0] * e1 + kick[1] * e2)
        positions.append(positions[-1] + velocity * ds * (1.0 - 0.18 * maturity))
    return np.asarray(positions)


def trim_polyline(points: np.ndarray, fraction: float) -> np.ndarray:
    fraction = float(np.clip(fraction, 0.0, 1.0))
    if fraction <= 0.0:
        return points[:1]
    if fraction >= 1.0:
        return points
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cumulative = np.concatenate(([0.0], np.cumsum(lengths)))
    target = fraction * cumulative[-1]
    index = int(np.searchsorted(cumulative, target, side="right") - 1)
    index = int(np.clip(index, 0, len(points) - 2))
    local = (target - cumulative[index]) / max(lengths[index], 1.0e-12)
    endpoint = points[index] * (1.0 - local) + points[index + 1] * local
    return np.vstack([points[: index + 1], endpoint])


def modulation_ring_points(
    center: Sequence[float],
    base_radius: float,
    amplitude: float,
    evpa_rad: float,
    *,
    plane: str = "xz",
    resolution: int = 241,
    scale: float = 0.34,
) -> np.ndarray:
    """A spatial curve whose radial excursion is 1+A cos 2(phi-psi)."""
    phi = np.linspace(0.0, 2.0 * np.pi, resolution)
    radius = base_radius * (1.0 + scale * amplitude * np.cos(2.0 * (phi - evpa_rad)))
    center = np.asarray(center, dtype=float)
    if plane == "xz":
        points = np.column_stack((radius * np.cos(phi), np.zeros_like(phi), radius * np.sin(phi)))
    elif plane == "xy":
        points = np.column_stack((radius * np.cos(phi), radius * np.sin(phi), np.zeros_like(phi)))
    else:
        raise ValueError("plane must be 'xz' or 'xy'")
    return points + center


def postprocess(image: np.ndarray, *, glow: float = 1.0, grain: float = 0.004) -> np.ndarray:
    """Cinematic finish: controlled bloom, blue shadows, vignette and fine grain."""
    rgb = np.asarray(image[..., :3], dtype=np.float32) / 255.0
    luminance = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    gate = np.clip((luminance - 0.38) / 0.5, 0.0, 1.0)[..., None]
    source = rgb * gate
    bloom_small = gaussian_filter(source, sigma=(2.4, 2.4, 0.0))
    bloom_large = gaussian_filter(source, sigma=(12.0, 12.0, 0.0))
    rgb = 1.0 - (1.0 - rgb) * (1.0 - glow * (0.42 * bloom_small + 0.20 * bloom_large))

    height, width = rgb.shape[:2]
    yy, xx = np.mgrid[-1.0:1.0:complex(height), -1.0:1.0:complex(width)]
    radius = np.sqrt((xx * 0.87) ** 2 + yy**2)
    vignette = np.clip(1.04 - 0.33 * radius**1.65, 0.68, 1.04)[..., None]
    rgb *= vignette
    rgb[..., 2] += 0.008 * (1.0 - luminance)
    if grain > 0.0:
        seed = int((float(rgb[0, 0, 0]) * 1e7 + width * 17 + height * 31)) & 0xFFFFFFFF
        rng = np.random.default_rng(seed)
        rgb += rng.normal(0.0, grain, rgb.shape[:2])[..., None]
    rgb = np.clip(rgb, 0.0, 1.0)
    return (rgb * 255.0 + 0.5).astype(np.uint8)


def draw_text(
    image: np.ndarray,
    text: str,
    xy: tuple[int, int],
    size: int,
    color: str = WHITE,
    *,
    anchor: str = "la",
    weight: str = "regular",
    tracking: int = 0,
    alpha: int = 255,
) -> np.ndarray:
    canvas = Image.fromarray(image, "RGB").convert("RGBA")
    text_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)
    font = ImageFont.truetype(FONT_MEDIUM if weight == "medium" else FONT_REGULAR, size=size)
    rgba = tuple(hex_rgb(color).astype(int).tolist()) + (int(alpha),)
    if tracking <= 0:
        draw.text(xy, text, font=font, fill=rgba, anchor=anchor)
    else:
        x, y = xy
        widths = [draw.textlength(char, font=font) for char in text]
        total = sum(widths) + tracking * max(len(text) - 1, 0)
        if "m" in anchor:
            x -= total / 2
        elif "r" in anchor:
            x -= total
        for char, width in zip(text, widths):
            draw.text((x, y), char, font=font, fill=rgba, anchor="la")
            x += width + tracking
    return np.asarray(Image.alpha_composite(canvas, text_layer).convert("RGB"))


def draw_line_2d(
    image: np.ndarray,
    points: Iterable[tuple[float, float]],
    color: str,
    width: int,
    *,
    alpha: int = 255,
) -> np.ndarray:
    canvas = Image.fromarray(image, "RGB").convert("RGBA")
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rgba = tuple(hex_rgb(color).astype(int).tolist()) + (int(alpha),)
    draw.line(list(points), fill=rgba, width=width, joint="curve")
    canvas = Image.alpha_composite(canvas, overlay)
    return np.asarray(canvas.convert("RGB"))


def write_png(path: Path, image: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(image, "RGB").save(path, compress_level=4)


def render_image(plotter: pv.Plotter, *, glow: float = 1.0, grain: float = 0.004) -> np.ndarray:
    image = plotter.screenshot(return_img=True)
    plotter.close()
    plotter.deep_clean()
    # Long frame sequences create hundreds of render windows.  VTK releases
    # their EGL resources deterministically only after Python drops the final
    # actor/mapper references, so collect here instead of relying on eventual GC.
    del plotter
    gc.collect()
    return postprocess(image, glow=glow, grain=grain)
