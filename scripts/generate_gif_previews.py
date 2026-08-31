#!/usr/bin/env python3
"""Generate deterministic same-stem GIF previews from canonical MP4 masters.

Every preview is derived from its final MP4 rather than rendered independently.
FFmpeg first builds a per-video palette, then applies that palette with restrained
ordered dithering. Completed previews are validated with Pillow before an atomic
promotion replaces the prior GIF.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.release_inventory import ANIMATION_NAMES  # noqa: E402


ANIMATIONS = ROOT / "animations"
GIF_FPS = 12
GIF_MAX_SIZE = (960, 540)
GIF_MAX_COLORS = 128
GIF_DITHER = "bayer"
GIF_BAYER_SCALE = 5


def _scale_filter() -> str:
    width, height = GIF_MAX_SIZE
    return (
        f"fps={GIF_FPS},"
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:"
        "force_divisible_by=2:flags=lanczos"
    )


def _run_ffmpeg(arguments: Sequence[str]) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-filter_threads",
            "1",
            "-filter_complex_threads",
            "1",
            *arguments,
        ],
        check=True,
    )


def inspect_gif(path: Path) -> dict[str, Any]:
    """Fully decode a GIF and return stable manifest metadata."""

    with Image.open(path) as image:
        if image.format != "GIF":
            raise ValueError(f"not a GIF: {path}")
        width, height = image.size
        if width > GIF_MAX_SIZE[0] or height > GIF_MAX_SIZE[1]:
            raise ValueError(f"GIF exceeds {GIF_MAX_SIZE[0]}x{GIF_MAX_SIZE[1]}: {path}")
        frame_count = int(getattr(image, "n_frames", 1))
        if frame_count < 2:
            raise ValueError(f"GIF is not animated: {path}")
        loop = image.info.get("loop")
        if loop != 0:
            raise ValueError(f"GIF must loop infinitely: {path}")

        duration_ms = 0
        for frame_index in range(frame_count):
            image.seek(frame_index)
            image.load()
            frame_duration = int(image.info.get("duration", 0))
            if frame_duration <= 0:
                raise ValueError(f"GIF frame has no positive duration: {path}")
            duration_ms += frame_duration

    approximate_fps = frame_count * 1000.0 / duration_ms
    if not 11.0 <= approximate_fps <= 13.0:
        raise ValueError(f"GIF frame rate is not approximately 12 fps: {path}")
    return {
        "format": "GIF",
        "width": width,
        "height": height,
        "frames": frame_count,
        "duration_ms": duration_ms,
        "loop": loop,
        "approx_fps": round(approximate_fps, 3),
    }


def generate_preview(name: str) -> Path:
    source = ANIMATIONS / f"{name}.mp4"
    destination = ANIMATIONS / f"{name}.gif"
    staging = destination.with_name(f"{destination.stem}.part{destination.suffix}")
    if not source.is_file():
        raise FileNotFoundError(source)

    staging.unlink(missing_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix=f"xpol-art-{name}-") as directory:
            palette = Path(directory) / "palette.png"
            _run_ffmpeg(
                [
                    "-i",
                    str(source),
                    "-vf",
                    f"{_scale_filter()},palettegen=max_colors={GIF_MAX_COLORS}:stats_mode=diff",
                    "-frames:v",
                    "1",
                    str(palette),
                ]
            )
            palette_use = (
                f"[0:v]{_scale_filter()}[preview];"
                f"[preview][1:v]paletteuse=dither={GIF_DITHER}:"
                f"bayer_scale={GIF_BAYER_SCALE}:diff_mode=rectangle"
            )
            _run_ffmpeg(
                [
                    "-i",
                    str(source),
                    "-i",
                    str(palette),
                    "-lavfi",
                    palette_use,
                    "-an",
                    "-map_metadata",
                    "-1",
                    "-loop",
                    "0",
                    str(staging),
                ]
            )
        inspect_gif(staging)
        os.replace(staging, destination)
    except BaseException:
        staging.unlink(missing_ok=True)
        raise
    return destination


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        action="append",
        choices=ANIMATION_NAMES,
        help="Generate only this preview; repeat to select several.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    selected = tuple(args.only) if args.only else ANIMATION_NAMES
    for name in selected:
        print(f"Generating GIF preview: {name}", flush=True)
        path = generate_preview(name)
        metadata = inspect_gif(path)
        print(
            f"  wrote {path.relative_to(ROOT)} "
            f"({metadata['width']}x{metadata['height']}, "
            f"{metadata['frames']} frames, {metadata['approx_fps']:.3f} fps)",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
