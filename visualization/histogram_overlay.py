"""Pillow overlay for a progressively accumulated azimuth histogram.

This is intentionally a presentation-only module.  It does not generate
events, infer polarization, or fit a modulation curve.  Reconstructed
azimuths and, optionally, already-determined fit parameters are supplied by
the caller.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray
from PIL import Image, ImageDraw, ImageFilter, ImageFont


TWO_PI = 2.0 * math.pi

_PANEL_RGB = (5, 8, 22)
_BORDER_RGB = (77, 233, 255)
_AMBER_RGB = (255, 198, 90)
_CYAN_RGB = (77, 233, 255)
_MAGENTA_RGB = (255, 92, 205)
_MUTED_RGB = (130, 148, 173)
_PEDESTAL_RGB = (154, 139, 196)


def _font_path() -> str:
    candidates = (
        "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
        "/usr/share/fonts/truetype/inter-v/Inter-Regular.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


_FONT_PATH = _font_path()


def _validated_samples(phi_samples: ArrayLike) -> NDArray[np.float64]:
    phis = np.asarray(phi_samples, dtype=np.float64)
    if phis.ndim != 1:
        raise ValueError("phi_samples must be a one-dimensional sequence")
    if np.any(~np.isfinite(phis)):
        raise ValueError("phi_samples must contain only finite values")
    return np.mod(phis, TWO_PI)


def _validate_render_inputs(
    size: tuple[int, int],
    progress: float,
    bins: int,
    fit_amplitude: float | None,
    fit_evpa_rad: float | None,
    explain_angular_response: bool,
    response_amplitude: float | None,
    response_evpa_rad: float | None,
    inference_opacity: float,
    panel_alpha: int,
    supersample: int,
) -> tuple[int, int, float, float]:
    if len(size) != 2:
        raise ValueError("size must be a (width, height) pair")
    width, height = size
    if not isinstance(width, int) or not isinstance(height, int):
        raise TypeError("size values must be integers")
    if width < 320 or height < 180:
        raise ValueError("size must be at least 320 by 180 pixels")
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 6:
        raise ValueError("bins must be an integer of at least 6")
    progress = float(progress)
    if not math.isfinite(progress) or not 0.0 <= progress <= 1.0:
        raise ValueError("progress must lie in [0, 1]")
    if (fit_amplitude is None) != (fit_evpa_rad is None):
        raise ValueError("fit_amplitude and fit_evpa_rad must be supplied together")
    if fit_amplitude is not None:
        fit_amplitude = float(fit_amplitude)
        fit_evpa_rad = float(fit_evpa_rad)
        if not math.isfinite(fit_amplitude) or not 0.0 <= fit_amplitude <= 1.0:
            raise ValueError("fit_amplitude must lie in [0, 1]")
        if not math.isfinite(fit_evpa_rad):
            raise ValueError("fit_evpa_rad must be finite")
    if not isinstance(explain_angular_response, bool):
        raise TypeError("explain_angular_response must be a boolean")
    if (response_amplitude is None) != (response_evpa_rad is None):
        raise ValueError(
            "response_amplitude and response_evpa_rad must be supplied together"
        )
    if response_amplitude is not None:
        response_amplitude = float(response_amplitude)
        response_evpa_rad = float(response_evpa_rad)
        if (
            not math.isfinite(response_amplitude)
            or not 0.0 <= response_amplitude <= 1.0
        ):
            raise ValueError("response_amplitude must lie in [0, 1]")
        if not math.isfinite(response_evpa_rad):
            raise ValueError("response_evpa_rad must be finite")
        if not explain_angular_response:
            raise ValueError(
                "response parameters require explain_angular_response=True"
            )
    if explain_angular_response:
        has_fit = fit_amplitude is not None
        has_response = response_amplitude is not None
        if has_fit == has_response:
            raise ValueError(
                "angular-response explanation requires either the supplied fit "
                "pair or the response pair, but not both"
            )
    inference_opacity = float(inference_opacity)
    if (
        not math.isfinite(inference_opacity)
        or not 0.0 <= inference_opacity <= 1.0
    ):
        raise ValueError("inference_opacity must lie in [0, 1]")
    if isinstance(panel_alpha, bool) or not isinstance(panel_alpha, int):
        raise TypeError("panel_alpha must be an integer")
    if not 0 <= panel_alpha <= 255:
        raise ValueError("panel_alpha must lie in [0, 255]")
    if isinstance(supersample, bool) or not isinstance(supersample, int):
        raise TypeError("supersample must be an integer")
    if not 1 <= supersample <= 4:
        raise ValueError("supersample must lie in [1, 4]")
    return width, height, progress, inference_opacity


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
) -> None:
    draw.text(xy, text, font=font, fill=fill, anchor="ma")


def _draw_dashed_polyline(
    draw: ImageDraw.ImageDraw,
    points: Sequence[tuple[int, int]],
    *,
    fill: tuple[int, int, int, int],
    width: int,
    dash: float,
    gap: float,
) -> None:
    """Draw a continuous-phase dashed polyline with Pillow primitives."""

    if len(points) < 2:
        return
    pattern = dash + gap
    distance_so_far = 0.0
    for start, end in zip(points[:-1], points[1:]):
        dx = float(end[0] - start[0])
        dy = float(end[1] - start[1])
        length = math.hypot(dx, dy)
        if length <= 1.0e-12:
            continue
        cursor = 0.0
        while cursor < length:
            phase = (distance_so_far + cursor) % pattern
            drawing = phase < dash
            boundary = dash - phase if drawing else pattern - phase
            run = min(boundary, length - cursor)
            if drawing and run > 0.0:
                t0 = cursor / length
                t1 = (cursor + run) / length
                draw.line(
                    (
                        start[0] + t0 * dx,
                        start[1] + t0 * dy,
                        start[0] + t1 * dx,
                        start[1] + t1 * dy,
                    ),
                    fill=fill,
                    width=width,
                )
            cursor += max(run, 1.0e-9)
        distance_so_far += length


def render_azimuth_histogram_panel(
    phi_samples: ArrayLike,
    *,
    size: tuple[int, int] = (860, 320),
    progress: float = 1.0,
    bins: int = 24,
    fit_amplitude: float | None = None,
    fit_evpa_rad: float | None = None,
    explain_angular_response: bool = False,
    response_amplitude: float | None = None,
    response_evpa_rad: float | None = None,
    inference_opacity: float = 1.0,
    panel_alpha: int = 198,
    supersample: int = 2,
    text_scale: float = 1.0,
    annotate: bool = True,
) -> Image.Image:
    """Render an anti-aliased, transparent RGBA azimuth panel.

    ``progress`` reveals the corresponding prefix of ``phi_samples``.  The
    vertical scale is derived from the complete supplied sequence, so bars
    visibly accumulate rather than being independently normalized per frame.

    If present, ``fit_amplitude`` and ``fit_evpa_rad`` are treated as supplied
    results.  The renderer only evaluates their cos(2 phi) display curve; it
    never estimates either quantity from the samples.

    With ``explain_angular_response=True``, the observed curve can come from
    that existing fit pair or from the explicit ``response_amplitude`` and
    ``response_evpa_rad`` pair.  The panel then adds a same-phase ideal
    100%-modulated reference and the uniform pedestal in the identity
    ``1 + A cos(2 phi) = (1 - A) + A [1 + cos(2 phi)]``.  All response values
    are declarations supplied by the caller; no detector response is inferred.

    ``inference_opacity`` fades only the supplied fit/response interpretation.
    Histogram samples, normalization, and curve parameters are unchanged.
    ``annotate=False`` hides ticks and legends for outreach compositions.
    """

    if not math.isfinite(text_scale) or text_scale <= 0:
        raise ValueError("text_scale must be finite and positive")
    width, height, progress, inference_opacity = _validate_render_inputs(
        size,
        progress,
        bins,
        fit_amplitude,
        fit_evpa_rad,
        explain_angular_response,
        response_amplitude,
        response_evpa_rad,
        inference_opacity,
        panel_alpha,
        supersample,
    )
    phis = _validated_samples(phi_samples)
    visible_count = int(math.floor(progress * len(phis) + 1.0e-12))
    visible_count = min(visible_count, len(phis))

    final_counts, _ = np.histogram(phis, bins=bins, range=(0.0, TWO_PI))
    shown_counts, _ = np.histogram(
        phis[:visible_count], bins=bins, range=(0.0, TWO_PI)
    )

    display_amplitude = fit_amplitude
    display_evpa_rad = fit_evpa_rad
    if explain_angular_response and response_amplitude is not None:
        display_amplitude = response_amplitude
        display_evpa_rad = response_evpa_rad

    scale = supersample
    canvas = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")

    def sx(value: float) -> int:
        return int(round(value * scale))

    def inference_alpha(value: int) -> int:
        return int(round(value * inference_opacity))

    corner = sx(min(width, height) * 0.055)
    inset = sx(max(2.0, min(width, height) * 0.008))
    draw.rounded_rectangle(
        (inset, inset, width * scale - inset - 1, height * scale - inset - 1),
        radius=corner,
        fill=(*_PANEL_RGB, panel_alpha),
        outline=(*_BORDER_RGB, 42),
        width=max(1, sx(1.0)),
    )

    plot_left = sx(width * 0.070)
    plot_right = sx(width * 0.958)
    plot_top = sx(height * 0.105)
    plot_bottom = sx(height * 0.710)
    plot_width = plot_right - plot_left
    plot_height = plot_bottom - plot_top

    # Only three spatial guides survive: the two periodic endpoints and pi.
    for fraction, alpha in ((0.0, 38), (0.5, 50), (1.0, 38)):
        x = int(round(plot_left + fraction * plot_width))
        draw.line(
            (x, plot_top, x, plot_bottom),
            fill=(*_BORDER_RGB, alpha),
            width=max(1, sx(0.8)),
        )
    draw.line(
        (plot_left, plot_bottom, plot_right, plot_bottom),
        fill=(*_MUTED_RGB, 86),
        width=max(1, sx(1.0)),
    )

    fit_peak = 0.0
    if display_amplitude is not None and visible_count:
        fit_peak = visible_count / bins * (1.0 + float(display_amplitude))
    ideal_peak = 2.0 * visible_count / bins if explain_angular_response else 0.0
    max_count = max(
        float(np.max(final_counts, initial=0)), fit_peak, ideal_peak, 1.0
    )
    y_max = max_count * 1.10
    slot = plot_width / bins
    bar_width = max(sx(2.0), int(round(slot * 0.68)))

    if explain_angular_response and visible_count:
        mean_count = visible_count / bins
        pedestal_count = mean_count * (1.0 - float(display_amplitude))
        pedestal_y = int(
            round(plot_bottom - pedestal_count / y_max * plot_height)
        )
        pedestal_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        pedestal_draw = ImageDraw.Draw(pedestal_layer, "RGBA")
        pedestal_draw.rectangle(
            (plot_left, pedestal_y, plot_right, plot_bottom),
            fill=(*_PEDESTAL_RGB, inference_alpha(34)),
        )
        _draw_dashed_polyline(
            pedestal_draw,
            [(plot_left, pedestal_y), (plot_right, pedestal_y)],
            fill=(*_PEDESTAL_RGB, inference_alpha(164)),
            width=max(1, sx(1.0)),
            dash=max(2.0, sx(5.0)),
            gap=max(2.0, sx(4.0)),
        )
        canvas = Image.alpha_composite(canvas, pedestal_layer)
        draw = ImageDraw.Draw(canvas, "RGBA")

    bar_glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(bar_glow, "RGBA")
    for index, count in enumerate(shown_counts):
        if count <= 0:
            continue
        x_center = plot_left + (index + 0.5) * slot
        top = plot_bottom - float(count) / y_max * plot_height
        box = (
            int(round(x_center - bar_width / 2)),
            int(round(top)),
            int(round(x_center + bar_width / 2)),
            plot_bottom,
        )
        glow_draw.rounded_rectangle(
            box,
            radius=max(1, sx(2.2)),
            fill=(*_AMBER_RGB, 118),
        )
    blur_radius = max(1.0, sx(4.2))
    canvas = Image.alpha_composite(
        canvas, bar_glow.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    )
    draw = ImageDraw.Draw(canvas, "RGBA")

    for index, count in enumerate(shown_counts):
        if count <= 0:
            continue
        x_center = plot_left + (index + 0.5) * slot
        top = plot_bottom - float(count) / y_max * plot_height
        box = (
            int(round(x_center - bar_width / 2)),
            int(round(top)),
            int(round(x_center + bar_width / 2)),
            plot_bottom,
        )
        draw.rounded_rectangle(
            box,
            radius=max(1, sx(1.8)),
            fill=(*_AMBER_RGB, 188),
        )
        draw.line(
            (box[0] + sx(1.4), box[1], box[2] - sx(1.4), box[1]),
            fill=(255, 232, 167, 232),
            width=max(1, sx(1.0)),
        )

    if display_amplitude is not None and visible_count:
        fit_phi = np.linspace(0.0, TWO_PI, max(241, width // 2))
        mean_count = visible_count / bins
        fit_count = mean_count * (
            1.0
            + float(display_amplitude)
            * np.cos(2.0 * (fit_phi - float(display_evpa_rad)))
        )
        fit_points = [
            (
                int(round(plot_left + phi / TWO_PI * plot_width)),
                int(round(plot_bottom - value / y_max * plot_height)),
            )
            for phi, value in zip(fit_phi, fit_count)
        ]
        if explain_angular_response:
            ideal_count = mean_count * (
                1.0 + np.cos(2.0 * (fit_phi - float(display_evpa_rad)))
            )
            ideal_points = [
                (
                    int(round(plot_left + phi / TWO_PI * plot_width)),
                    int(round(plot_bottom - value / y_max * plot_height)),
                )
                for phi, value in zip(fit_phi, ideal_count)
            ]
            _draw_dashed_polyline(
                draw,
                ideal_points,
                fill=(*_MAGENTA_RGB, inference_alpha(238)),
                width=max(2, sx(1.45)),
                dash=max(3.0, sx(7.0)),
                gap=max(2.0, sx(4.0)),
            )
        line_glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(line_glow, "RGBA")
        glow_draw.line(
            fit_points,
            fill=(*_CYAN_RGB, inference_alpha(174)),
            width=max(2, sx(3.4)),
            joint="curve",
        )
        canvas = Image.alpha_composite(
            canvas,
            line_glow.filter(ImageFilter.GaussianBlur(radius=max(1.0, sx(3.0)))),
        )
        draw = ImageDraw.Draw(canvas, "RGBA")
        draw.line(
            fit_points,
            fill=(*_CYAN_RGB, inference_alpha(242)),
            width=max(2, sx(1.6)),
            joint="curve",
        )

    if annotate:
        tick_font = ImageFont.truetype(_FONT_PATH, sx(text_scale * max(12, int(height * 0.055))))
        axis_font = ImageFont.truetype(_FONT_PATH, sx(text_scale * max(12, int(height * 0.050))))
        tick_y = sx(height * 0.765)
        for x, label in (
            (plot_left, "0"),
            ((plot_left + plot_right) / 2, "π"),
            (plot_right, "2π"),
        ):
            _draw_centered_text(
                draw,
                (x, tick_y),
                label,
                tick_font,
                (*_MUTED_RGB, 220),
            )
        _draw_centered_text(
            draw,
            ((plot_left + plot_right) / 2, sx(height * 0.895)),
            "azimuth φ",
            axis_font,
            (*_BORDER_RGB, 224),
        )

        if explain_angular_response:
            legend_font = ImageFont.truetype(
                _FONT_PATH, sx(text_scale * max(8, int(height * 0.035)))
            )
            legend_y = sx(height * 0.056)
            legend_specs = (
                (0.074, _MAGENTA_RGB, "IDEAL P=100%", True),
                (0.370, _CYAN_RGB, "ANGULAR BLUR", False),
                (0.666, _PEDESTAL_RGB, "UNIFORM PEDESTAL", True),
            )
            sample_length = sx(width * 0.023)
            label_gap = sx(width * 0.008)
            for x_fraction, color, label, dashed in legend_specs:
                line_left = sx(width * x_fraction)
                line_right = line_left + sample_length
                if dashed:
                    _draw_dashed_polyline(
                        draw,
                        [(line_left, legend_y), (line_right, legend_y)],
                        fill=(*color, inference_alpha(224)),
                        width=max(1, sx(1.2)),
                        dash=max(2.0, sx(4.0)),
                        gap=max(1.5, sx(2.5)),
                    )
                else:
                    draw.line(
                        (line_left, legend_y, line_right, legend_y),
                        fill=(*color, inference_alpha(232)),
                        width=max(1, sx(1.4)),
                    )
                draw.text(
                    (line_right + label_gap, legend_y),
                    label,
                    font=legend_font,
                    fill=(*color, inference_alpha(224)),
                    anchor="lm",
                )

    if supersample > 1:
        canvas = canvas.resize((width, height), Image.Resampling.LANCZOS)
    return canvas


def composite_azimuth_histogram_overlay(
    background: Image.Image | NDArray[np.uint8],
    phi_samples: ArrayLike,
    *,
    box: tuple[int, int, int, int],
    progress: float = 1.0,
    bins: int = 24,
    fit_amplitude: float | None = None,
    fit_evpa_rad: float | None = None,
    explain_angular_response: bool = False,
    response_amplitude: float | None = None,
    response_evpa_rad: float | None = None,
    inference_opacity: float = 1.0,
    panel_alpha: int = 198,
    supersample: int = 2,
) -> Image.Image | NDArray[np.uint8]:
    """Alpha-composite an azimuth panel into ``box`` on a still or frame.

    Pillow inputs produce a Pillow image.  NumPy RGB/RGBA inputs produce a
    NumPy array with the same channel count, which makes this helper directly
    usable by the existing VTK-to-frame rendering pipeline.
    """

    if len(box) != 4:
        raise ValueError("box must be (left, top, right, bottom)")
    left, top, right, bottom = box
    if not all(isinstance(value, int) for value in box):
        raise TypeError("box values must be integers")
    if right <= left or bottom <= top:
        raise ValueError("box must have positive width and height")

    was_array = isinstance(background, np.ndarray)
    input_channels = 0
    if was_array:
        array = np.asarray(background)
        if array.dtype != np.uint8 or array.ndim != 3 or array.shape[2] not in (3, 4):
            raise TypeError("NumPy backgrounds must be uint8 RGB or RGBA arrays")
        input_channels = int(array.shape[2])
        base = Image.fromarray(array, "RGB" if input_channels == 3 else "RGBA")
    elif isinstance(background, Image.Image):
        base = background
    else:
        raise TypeError("background must be a Pillow image or uint8 RGB/RGBA array")

    panel = render_azimuth_histogram_panel(
        phi_samples,
        size=(right - left, bottom - top),
        progress=progress,
        bins=bins,
        fit_amplitude=fit_amplitude,
        fit_evpa_rad=fit_evpa_rad,
        explain_angular_response=explain_angular_response,
        response_amplitude=response_amplitude,
        response_evpa_rad=response_evpa_rad,
        inference_opacity=inference_opacity,
        panel_alpha=panel_alpha,
        supersample=supersample,
    )
    original_mode = base.mode
    composed = base.convert("RGBA")
    composed.alpha_composite(panel, dest=(left, top))

    if was_array:
        output_mode = "RGB" if input_channels == 3 else "RGBA"
        return np.asarray(composed.convert(output_mode)).copy()
    return composed.convert(original_mode) if original_mode in ("RGB", "RGBA") else composed


__all__ = [
    "composite_azimuth_histogram_overlay",
    "render_azimuth_histogram_panel",
]
