#!/usr/bin/env python3
"""Derive distributable 480p30 MP4s and small animated WebPs from ignored native 1080p60 masters."""

import argparse
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.render_profiles import PROFILES, WEBP_FPS, WEBP_SIZES, expected_frames
from scripts.release_inventory import ANIMATION_NAMES
from scripts.video_watermark import WATERMARK_TAG
from scripts.export_manifest import inspect_webp, master_manifest, validate_video
from scripts.verify_release import _probe_video


def export_webp(movie: Path, orientation: str) -> None:
    """The picture that plays inside a README. A GIF of these grainy scenes is eight times larger."""
    width, height = WEBP_SIZES[orientation]
    staged = movie.with_suffix(".part.webp")
    try:
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(movie), "-an", "-map_metadata", "-1",
            "-vf", f"fps={WEBP_FPS},scale={width}:{height}:flags=lanczos", "-c:v", "libwebp_anim",
            "-quality", "60", "-compression_level", "5", "-loop", "0", str(staged),
        ], check=True)
        inspect_webp(staged, orientation)
        os.replace(staged, movie.with_suffix(".webp"))
    finally:
        staged.unlink(missing_ok=True)


def export_preview(name: str, orientation: str) -> None:
    profile = PROFILES[orientation]
    source = ROOT / profile.master_directory / f"{name}.mp4"
    validate_video(source, _probe_video(source), orientation, master=True)
    destination = ROOT / profile.directory / source.name
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_suffix(".part.mp4")
    width, height = profile.preview_size
    try:
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-filter_threads", "1",
            "-i", str(source), "-an", "-vf", f"fps=30,scale={width}:{height}:flags=lanczos,setsar=1",
            "-frames:v", str(expected_frames(name, 30)), "-c:v", "libx264", "-crf", "18",
            "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-metadata", f"comment={WATERMARK_TAG}", str(staged),
        ], check=True)
        validate_video(staged, _probe_video(staged), orientation)
        os.replace(staged, destination)
    except BaseException:
        staged.unlink(missing_ok=True)
        raise
    export_webp(destination, orientation)
    print(f"Exported {orientation}/480p30/{name}: MP4 + WebP", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=tuple(PROFILES), required=True)
    parser.add_argument("--only", action="append", choices=ANIMATION_NAMES)
    args = parser.parse_args()
    for name in args.only or ANIMATION_NAMES:
        export_preview(name, args.format)
    master_directory = ROOT / PROFILES[args.format].master_directory
    if all((master_directory / f"{name}.mp4").is_file() for name in ANIMATION_NAMES):
        master_manifest(ROOT, args.format)


if __name__ == "__main__":
    main()
