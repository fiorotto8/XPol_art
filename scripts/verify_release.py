#!/usr/bin/env python3
"""Verify the checksummed still and animation release set.

This is intentionally independent of the renderer.  It checks the committed
artifacts against ``render_manifest.json`` and can optionally ask FFmpeg to
decode every video stream end to end.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.generate_gif_previews import GIF_MAX_SIZE, inspect_gif  # noqa: E402
from scripts.release_inventory import (  # noqa: E402
    ANIMATION_CODEC,
    ANIMATION_FRAME_RATE,
    ANIMATION_NAMES,
    ANIMATION_PIXEL_FORMAT,
    ANIMATION_SIZE,
    EXPECTED_RELEASE_PATHS,
    STILL_SIZE,
)


DEFAULT_MANIFEST = ROOT / "render_manifest.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _resolve_artifact(relative_path: str) -> Path:
    relative = Path(relative_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"artifact path must stay inside the repository: {relative_path}")
    path = (ROOT / relative).resolve()
    if not path.is_relative_to(ROOT.resolve()):
        raise ValueError(f"artifact path escaped the repository: {relative_path}")
    return path


def _probe_video(path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _decode_video(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def _validate_video_contract(relative_path: str, media: dict[str, Any]) -> None:
    streams = media.get("streams")
    if not isinstance(streams, list) or len(streams) != 1:
        raise ValueError(f"MP4 must contain exactly one video stream: {relative_path}")
    stream = streams[0]
    expected = {
        "codec_name": ANIMATION_CODEC,
        "width": ANIMATION_SIZE[0],
        "height": ANIMATION_SIZE[1],
        "pix_fmt": ANIMATION_PIXEL_FORMAT,
        "r_frame_rate": ANIMATION_FRAME_RATE,
    }
    actual = {key: stream.get(key) for key in expected}
    if actual != expected:
        raise ValueError(f"MP4 violates the production contract: {relative_path}")


def _tracked_release_artifacts() -> set[str] | None:
    """Return tracked release media, ignoring unrelated untracked render debris."""

    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--", "figures", "animations"],
            check=False,
            capture_output=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    paths = result.stdout.decode("utf-8").split("\0")
    return {
        relative_path
        for relative_path in paths
        if Path(relative_path).suffix.lower() in {".png", ".mp4", ".gif"}
        and (ROOT / relative_path).is_file()
    }


def verify_release(manifest_path: Path, *, decode_videos: bool = False) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("manifest_schema_version") != 2:
        raise ValueError("unsupported or missing manifest schema version")
    with (ROOT / "pyproject.toml").open("rb") as stream:
        package_version = str(tomllib.load(stream)["project"]["version"])
    if manifest.get("project_version") != package_version:
        raise ValueError("manifest and package versions do not match")
    records = manifest.get("files")
    if not isinstance(records, list) or not records:
        raise ValueError("manifest must contain a non-empty files list")

    declared: set[str] = set()
    records_by_path: dict[str, dict[str, Any]] = {}
    png_count = 0
    mp4_count = 0
    gif_count = 0
    total_bytes = 0
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("path"), str):
            raise TypeError("each manifest record must contain a string path")
        relative_path = record["path"]
        if relative_path in declared:
            raise ValueError(f"duplicate manifest record: {relative_path}")
        declared.add(relative_path)
        records_by_path[relative_path] = record
        path = _resolve_artifact(relative_path)
        if not path.is_file():
            raise FileNotFoundError(relative_path)

        actual_bytes = path.stat().st_size
        if actual_bytes != record.get("bytes"):
            raise ValueError(f"byte-size mismatch: {relative_path}")
        if _sha256(path) != record.get("sha256"):
            raise ValueError(f"SHA-256 mismatch: {relative_path}")
        total_bytes += actual_bytes

        if path.suffix.lower() == ".png":
            with Image.open(path) as image:
                image.load()
                expected_size = (record.get("width"), record.get("height"))
                if image.size != expected_size:
                    raise ValueError(f"PNG dimensions mismatch: {relative_path}")
                if image.size != STILL_SIZE:
                    raise ValueError(f"PNG violates the production size: {relative_path}")
                if image.mode != "RGB":
                    raise ValueError(f"PNG must be RGB: {relative_path}")
            png_count += 1
        elif path.suffix.lower() == ".mp4":
            media = _probe_video(path)
            if media != record.get("media"):
                raise ValueError(f"video metadata mismatch: {relative_path}")
            _validate_video_contract(relative_path, media)
            if decode_videos:
                _decode_video(path)
            mp4_count += 1
        elif path.suffix.lower() == ".gif":
            media = inspect_gif(path)
            if media != record.get("media"):
                raise ValueError(f"GIF metadata mismatch: {relative_path}")
            if (media["width"], media["height"]) != GIF_MAX_SIZE:
                raise ValueError(f"GIF violates the production size: {relative_path}")
            gif_count += 1
        else:
            raise ValueError(f"unsupported release artifact: {relative_path}")

    tracked = _tracked_release_artifacts()
    if tracked is not None and tracked != declared:
        missing = sorted(declared - tracked)
        unlisted = sorted(tracked - declared)
        raise ValueError(f"manifest inventory mismatch; missing={missing}, unlisted={unlisted}")
    if list((ROOT / "animations").glob("*.part.mp4")):
        raise ValueError("incomplete .part.mp4 files are present")
    if list((ROOT / "animations").glob("*.part.gif")):
        raise ValueError("incomplete .part.gif files are present")
    if list((ROOT / "animations").glob("*.palette.png")):
        raise ValueError("temporary GIF palettes are present")
    expected = set(EXPECTED_RELEASE_PATHS)
    if declared != expected:
        missing = sorted(expected - declared)
        unexpected = sorted(declared - expected)
        raise ValueError(
            f"release roster mismatch; missing={missing}, unexpected={unexpected}"
        )

    for name in ANIMATION_NAMES:
        mp4_path = f"animations/{name}.mp4"
        gif_path = f"animations/{name}.gif"
        if gif_path not in declared:
            raise ValueError(f"same-stem GIF is missing for {mp4_path}")
        video_media = records_by_path[mp4_path]["media"]
        gif_media = records_by_path[gif_path]["media"]
        stream = video_media["streams"][0]
        source_ratio = int(stream["width"]) / int(stream["height"])
        preview_ratio = int(gif_media["width"]) / int(gif_media["height"])
        if abs(source_ratio - preview_ratio) > 0.005:
            raise ValueError(f"GIF aspect ratio mismatch: {gif_path}")
        source_duration = float(video_media["format"]["duration"])
        preview_duration = int(gif_media["duration_ms"]) / 1000.0
        if abs(source_duration - preview_duration) > 0.11:
            raise ValueError(f"GIF duration mismatch: {gif_path}")

    if manifest.get("artifact_count") != len(records):
        raise ValueError("manifest artifact count mismatch")
    if manifest.get("artifact_bytes") != total_bytes:
        raise ValueError("manifest aggregate byte-size mismatch")

    print(
        f"release verified: {png_count} PNGs, {mp4_count} MP4s, {gif_count} GIFs, "
        f"{total_bytes:,} bytes"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="manifest to validate (default: render_manifest.json)",
    )
    parser.add_argument(
        "--decode-videos",
        action="store_true",
        help="fully decode every MP4 after metadata and checksum validation",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        verify_release(args.manifest.resolve(), decode_videos=args.decode_videos)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        print(f"release verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
