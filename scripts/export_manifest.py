"""Strict contracts for distributed 480p30 previews and local 1080p60 masters."""

from pathlib import Path
import json
import subprocess

from PIL import Image

from scripts.generate_gif_previews import inspect_gif
from scripts.release_inventory import ANIMATION_NAMES, EXPECTED_RELEASE_PATHS, STILL_SIZE
from scripts.render_profiles import PROFILES, expected_frames, DURATIONS
from scripts.video_watermark import WATERMARK_TAG
from scripts.verify_release import _probe_video, _sha256, _decode_video


def validate_video(path: Path, media: dict, orientation: str, *, master: bool = False) -> None:
    name = path.stem.removesuffix(".part")
    profile = PROFILES[orientation]
    width, height = profile.size if master else profile.preview_size
    fps = 60 if master else 30
    expected = dict(codec_name="h264", width=width, height=height,
                    pix_fmt="yuv420p", r_frame_rate=f"{fps}/1",
                    nb_frames=str(expected_frames(name, fps)))
    streams = media.get("streams", [])
    if len(streams) != 1 or any(streams[0].get(k) != v for k, v in expected.items()):
        raise ValueError(f"video violates the production contract: {path}; expected {expected}")
    if abs(float(media["format"]["duration"]) - DURATIONS[name]) > 0.001:
        raise ValueError(f"video duration mismatch: {path}")
    tags = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "json", str(path)
    ], text=True))
    if tags.get("format", {}).get("tags", {}).get("comment") != WATERMARK_TAG:
        raise ValueError(f"missing attribution metadata: {path}")


def media_record(root: Path, relative: str, *, master: bool = False, decode: bool = False) -> dict:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"artifact escaped the repository: {relative}")
    record = dict(path=relative, bytes=path.stat().st_size, sha256=_sha256(path))
    if path.suffix == ".png":
        with Image.open(path) as image:
            image.load()
            if image.mode != "RGB" or image.size != STILL_SIZE:
                raise ValueError(f"invalid still image: {path}")
            record.update(width=image.width, height=image.height)
    else:
        orientation = Path(relative).parts[1]
        if path.suffix == ".mp4":
            media = _probe_video(path)
            validate_video(path, media, orientation, master=master)
            if decode:
                _decode_video(path)
        else:
            media = inspect_gif(path, PROFILES[orientation].preview_size)
            if (media["width"], media["height"]) != PROFILES[orientation].preview_size:
                raise ValueError(f"GIF dimensions mismatch: {path}")
            if media["frames"] != expected_frames(path.stem, 30):
                raise ValueError(f"GIF frame count mismatch: {path}")
            if abs(media["duration_ms"] / 1000 - DURATIONS[path.stem]) > 0.02:
                raise ValueError(f"GIF duration mismatch: {path}")
        record["media"] = media
    return record


def collect_release(root: Path, *, decode: bool = False) -> list[dict]:
    missing = [p for p in EXPECTED_RELEASE_PATHS if not (root / p).is_file()]
    if missing:
        raise FileNotFoundError(f"cannot write an incomplete release manifest; missing: {missing}")
    actual = {p.relative_to(root).as_posix() for p in (root / "animations").rglob("*")
              if p.suffix in (".mp4", ".gif", ".png") and "1080p60" not in p.parts}
    expected = {p for p in EXPECTED_RELEASE_PATHS if p.startswith("animations/")}
    if actual != expected:
        raise ValueError(f"preview inventory mismatch: missing={expected-actual}, extra={actual-expected}")
    return [media_record(root, p, decode=decode) for p in EXPECTED_RELEASE_PATHS]


def master_manifest(root: Path, orientation: str, *, verify: bool = False, decode: bool = False) -> None:
    directory = root / PROFILES[orientation].master_directory
    expected = {f"{name}.mp4" for name in ANIMATION_NAMES}
    actual = {p.name for p in directory.iterdir() if p.suffix in (".mp4", ".gif", ".png")}
    if actual != expected:
        raise ValueError(f"local master inventory mismatch in {directory}")
    records = [media_record(root, f"{PROFILES[orientation].master_directory}/{name}",
                            master=True, decode=decode) for name in sorted(expected)]
    document = dict(format=orientation, fps=60, size=list(PROFILES[orientation].size),
                    provenance="native scene renders", files=records)
    path = directory / "render_manifest.json"
    if verify:
        if json.loads(path.read_text()) != document:
            raise ValueError(f"local master manifest mismatch: {path}")
    else:
        staging = path.with_suffix(".part.json")
        staging.write_text(json.dumps(document, indent=2) + "\n")
        staging.replace(path)
