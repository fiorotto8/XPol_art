"""Canonical names and paths for the publication artifact set."""

from __future__ import annotations


STILL_SIZE = (3840, 2160)
ANIMATION_SIZE = (1920, 1080)
ANIMATION_CODEC = "h264"
ANIMATION_PIXEL_FORMAT = "yuv420p"
ANIMATION_FPS = 60
ANIMATION_FRAME_RATE = f"{ANIMATION_FPS}/1"


STILL_NAMES = (
    "cross_section_02kev",
    "cross_section_10kev",
    "cross_section_80kev",
    "direction_globe_polarized",
    "direction_globe_unpolarized",
    "photoelectric_interaction",
    "gas_cell_polarimeter",
    "tracks_to_modulation",
    "polarization_angle_phase",
    "polarization_degree_amplitude",
    "hero",
)

CORE_ANIMATION_NAMES = (
    "energy_evolution",
    "energy_evolution_unpolarized",
    "energy_evolution_direction_globe",
    "energy_evolution_direction_globe_unpolarized",
    "photoelectric_interactions",
    "gas_cell_orbit",
    "tracks_to_modulation_animation",
    "polarization_angle_animation",
    "polarization_degree_animation",
)

COMPANION_ANIMATION_NAMES = (
    "tracks_accumulation",
    "polarization_degree",
    "polarization_angle",
)

# The release contains both the cinematic VTK set and the complementary
# top-down statistical views.  The latter have their own Matplotlib renderer,
# so render_all must not dispatch them through its VTK-only render_animation.
ANIMATION_NAMES = CORE_ANIMATION_NAMES + COMPANION_ANIMATION_NAMES
ALL_NAMES = STILL_NAMES + ANIMATION_NAMES
CORE_RENDER_NAMES = STILL_NAMES + CORE_ANIMATION_NAMES
STILL_PATHS = tuple(f"figures/{name}.png" for name in STILL_NAMES)
ANIMATION_MP4_PATHS = tuple(f"animations/{orientation}/480p30/{name}.mp4" for orientation in ("landscape", "vertical") for name in ANIMATION_NAMES)
ANIMATION_GIF_PATHS = tuple(f"animations/{orientation}/480p30/{name}.gif" for orientation in ("landscape", "vertical") for name in ANIMATION_NAMES)
EXPECTED_RELEASE_PATHS = STILL_PATHS + ANIMATION_MP4_PATHS + ANIMATION_GIF_PATHS
