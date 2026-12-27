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

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.release_inventory import EXPECTED_RELEASE_PATHS  # noqa: E402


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
    media = json.loads(result.stdout)
    # newer FFmpeg versions report extra empty sections
    return {key: media[key] for key in ("streams", "format")}


def _decode_video(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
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


def _tracked_release_artifacts() -> set[str] | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--", "figures", "animations"],
            check=False, capture_output=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return {p for p in result.stdout.decode().split("\0")
            if Path(p).suffix in (".png", ".mp4", ".webp")}


def verify_release(manifest_path: Path, *, decode_videos: bool = False) -> None:
    from scripts.export_manifest import collect_release
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    with (ROOT / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    if manifest.get("manifest_schema_version") != 4 or manifest.get("project_version") != version:
        raise ValueError("invalid release manifest version")
    records = collect_release(ROOT, decode=decode_videos)
    if records != manifest.get("files"):
        raise ValueError("release checksums or media metadata differ from the manifest")
    tracked = _tracked_release_artifacts()
    if tracked is not None and tracked != set(EXPECTED_RELEASE_PATHS):
        raise ValueError(f"tracked media must be the stills and 480p30 previews only; "
                         f"missing={set(EXPECTED_RELEASE_PATHS)-tracked}, extra={tracked-set(EXPECTED_RELEASE_PATHS)}")
    if manifest.get("artifact_count") != len(records) or manifest.get("artifact_bytes") != sum(r["bytes"] for r in records):
        raise ValueError("release manifest totals mismatch")
    print(f"release verified: {len(records)} files; no tracked 1080p masters")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--decode-videos", action="store_true")
    parser.add_argument("--masters", action="store_true", help="Also verify ignored local 1080p60 masters")
    args = parser.parse_args()
    try:
        verify_release(args.manifest, decode_videos=args.decode_videos)
        if args.masters:
            from scripts.export_manifest import master_manifest
            for orientation in ("landscape", "vertical"):
                master_manifest(ROOT, orientation, verify=True, decode=args.decode_videos)
            print("local 1080p60 masters verified")
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        print(f"release verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
