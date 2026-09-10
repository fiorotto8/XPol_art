"""Native text-free scene panels composed on a 9:16 canvas.

Consumes the original scene geometry, samples, and timeline state. No landscape
master is cropped or stretched, and no scientific sampling is reimplemented.
Coordinates below use a 1080x1920 design grid and scale together for drafts.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

from visualization import scenes
from visualization.histogram_overlay import render_azimuth_histogram_panel


class PortraitCanvas:
    def __init__(self, size: tuple[int, int]):
        self.scale = size[0] / 1080
        self.image = Image.new("RGB", size, "#050816")

    def panel(self, frame: np.ndarray, x: int, y: int) -> None:
        height, width = frame.shape[:2]
        edge = max(1, round(35*self.scale))
        xx = np.minimum(np.arange(width), np.arange(width)[::-1]) / edge
        yy = np.minimum(np.arange(height), np.arange(height)[::-1]) / edge
        alpha = np.clip(yy[:, None], 0, 1) * np.clip(xx[None, :], 0, 1)
        mask = Image.fromarray((alpha*255).astype(np.uint8))
        self.image.paste(Image.fromarray(frame), (round(x*self.scale), round(y*self.scale)), mask)

    def dimensions(self, width: int, height: int) -> tuple[int, int]:
        return (round(width*self.scale), round(height*self.scale))

    def frame(self) -> np.ndarray:
        return np.asarray(self.image).copy()


def portrait_frame(name: str, progress: float, *, size: tuple[int, int],
                   energy_state: tuple[float, float], accumulation_data=None,
                   visible_event_count: int | None = None, interaction_events=None) -> np.ndarray:
    canvas = PortraitCanvas(size)
    panel_size = canvas.dimensions(900, 760)
    panel_y = 385
    if name.startswith("energy_evolution"):
        energy, orbit = energy_state
        polarization = 0.0 if name.endswith("unpolarized") else 1.0
        globe = "direction_globe" in name
        args = dict(size=panel_size, polarization=polarization, evpa_rad=math.radians(28),
                    annotate=False, camera_zoom=0.77)
        if globe:
            panel = scenes.direction_globe_frame(energy, orbit=math.radians(8)+1.8*orbit, **args)
        else:
            panel = scenes.cross_section_frame(energy, orbit=orbit, sample_direction_count=0,
                                               show_angular_cues=False, show_readout_shadow=True, **args)
        canvas.panel(panel, 45, 418)
    elif name in ("polarization_angle_animation", "polarization_degree_animation"):
        angle = name == "polarization_angle_animation"
        function = scenes.modulation_angle_frame if angle else scenes.modulation_degree_frame
        panel = function(progress, size=panel_size, annotate=False, camera_zoom=0.85)
        canvas.panel(panel, 45, 425)
    elif name in ("gas_cell_orbit", "photoelectric_interactions"):
        gas = name == "gas_cell_orbit"
        if gas:
            panel = scenes.gas_cell_frame(size=panel_size, orbit=0.18*math.sin(2*math.pi*progress),
                                          annotate=False, camera_zoom=0.72)
        else:
            panel = scenes.photoelectric_interaction_frame(progress, size=panel_size,
                      events=interaction_events, annotate=False, camera_zoom=0.75)
        canvas.panel(panel, 45, panel_y)
    elif name == "tracks_to_modulation_animation":
        data = accumulation_data
        if data is None or visible_event_count is None:
            raise ValueError("portrait accumulation requires the shared event data and frame count")
        count = visible_event_count
        panel = scenes.accumulation_frame(min(progress*12/9, 1), size=canvas.dimensions(1000, 1000),
                    data=data, visible_event_count=count, annotate=False, portrait=True)
        canvas.panel(panel, 40, 150)
        histogram = render_azimuth_histogram_panel(
            data.phis, size=(900, 240),
            progress=count/len(data.phis), bins=24,
            fit_amplitude=scenes.ACCUMULATION_MU100,
            fit_evpa_rad=scenes.ACCUMULATION_EVPA_RAD,
            inference_opacity=scenes._accumulation_inference_opacity(count),
            panel_alpha=184, supersample=2, annotate=False,
        )
        histogram = histogram.resize(canvas.dimensions(900, 240), Image.Resampling.LANCZOS)
        canvas.image.paste(histogram, (round(70*canvas.scale), round(1160*canvas.scale)), histogram)
    else:
        raise KeyError(name)
    return canvas.frame()
