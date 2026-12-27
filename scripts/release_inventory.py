"""Canonical names and paths for the publication artifact set."""

from __future__ import annotations

from visualization.story import NAMES

STILL_SIZE = (3840, 2160)
STILL_NAMES = ANIMATION_NAMES = NAMES          # every shot has one 4K figure and one clip per orientation
ORIENTATIONS = ("landscape", "vertical")
STILL_PATHS = tuple(f"figures/{name}.png" for name in STILL_NAMES)
ANIMATION_MP4_PATHS = tuple(f"animations/{o}/480p30/{name}.mp4" for o in ORIENTATIONS for name in ANIMATION_NAMES)
ANIMATION_WEBP_PATHS = tuple(f"animations/{o}/480p30/{name}.webp" for o in ORIENTATIONS for name in ANIMATION_NAMES)
EXPECTED_RELEASE_PATHS = STILL_PATHS + ANIMATION_MP4_PATHS + ANIMATION_WEBP_PATHS
