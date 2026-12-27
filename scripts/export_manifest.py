#!/usr/bin/env python3
"""Write render_manifest.json; strict contracts for the distributed previews and the local 1080p60 masters."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tomllib

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.release_inventory import ANIMATION_NAMES, EXPECTED_RELEASE_PATHS, STILL_SIZE  # noqa: E402
from scripts.render_profiles import DURATIONS, PROFILES, WEBP_FPS, WEBP_SIZES, expected_frames  # noqa: E402
from scripts.video_watermark import WATERMARK_TAG, WATERMARK_TEXT  # noqa: E402
from scripts.verify_release import _probe_video, _sha256, _decode_video  # noqa: E402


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


def inspect_webp(path: Path, orientation: str) -> dict:
    """Decode every frame of an animated preview and check its size, loop and length."""
    with Image.open(path) as image:
        frames, duration = getattr(image, "n_frames", 1), 0
        if image.format != "WEBP" or image.size != WEBP_SIZES[orientation] or image.info.get("loop") != 0:
            raise ValueError(f"not an endless {WEBP_SIZES[orientation]} WebP: {path}")
        for i in range(frames):
            image.seek(i)
            image.load()
            duration += image.info["duration"]
    # the encoder may merge identical frames, so the length is the contract, not the count
    if frames < 2 or abs(duration / 1000 - DURATIONS[path.name.split(".")[0]]) > 1 / WEBP_FPS:
        raise ValueError(f"WebP duration mismatch: {path}")
    return dict(format="WEBP", width=image.width, height=image.height, frames=frames, duration_ms=duration, loop=0)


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
            media = inspect_webp(path, orientation)
        record["media"] = media
    return record


def collect_release(root: Path, *, decode: bool = False) -> list[dict]:
    missing = [p for p in EXPECTED_RELEASE_PATHS if not (root / p).is_file()]
    if missing:
        raise FileNotFoundError(f"cannot write an incomplete release manifest; missing: {missing}")
    actual = {p.relative_to(root).as_posix() for p in (root / "animations").rglob("*")
              if p.suffix in (".mp4", ".webp", ".png") and "1080p60" not in p.parts}
    expected = {p for p in EXPECTED_RELEASE_PATHS if p.startswith("animations/")}
    if actual != expected:
        raise ValueError(f"preview inventory mismatch: missing={expected-actual}, extra={actual-expected}")
    return [media_record(root, p, decode=decode) for p in EXPECTED_RELEASE_PATHS]


def master_manifest(root: Path, orientation: str, *, verify: bool = False, decode: bool = False) -> None:
    directory = root / PROFILES[orientation].master_directory
    expected = {f"{name}.mp4" for name in ANIMATION_NAMES}
    actual = {p.name for p in directory.iterdir() if p.suffix in (".mp4", ".webp", ".png")}
    if not expected <= actual:                 # the masters of the first set may share the folder
        raise ValueError(f"missing local masters in {directory}: {sorted(expected - actual)}")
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


def write_manifest() -> Path:
    records = collect_release(ROOT)
    with (ROOT / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    manifest = {
        "manifest_schema_version": 4,
        "project_version": version,
        "animation_credit": WATERMARK_TEXT,
        "generators": {
            "events": "python -m visualization.events frames/events.npz",
            "masters": "scripts/render_all.py --quality production --format landscape|vertical",
            "stills": "scripts/render_all.py --stills",
            "previews": "scripts/export_previews.py --format landscape|vertical",
        },
        "distributed_animation_profile": {
            "fps": 30, "codec": "h264", "pixel_format": "yuv420p",
            "sizes": {o: list(p.preview_size) for o, p in PROFILES.items()},
            "source": "native 1080p60 MP4 masters, kept local and excluded from Git",
        },
        "webp_profile": {"fps": WEBP_FPS, "sizes": {o: list(s) for o, s in WEBP_SIZES.items()},
                         "loop": "infinite", "source": "same-stem 480p30 MP4"},
        "creator": {
            "name": "Davide Fiorina",
            "orcid": "https://orcid.org/0000-0002-7104-257X",
            "website": "https://fiorotto8.github.io/",
        },
        "license_scope": {
            "software": "MIT",
            "documentation_and_media": "CC-BY-4.0",
            "details": "LICENSES/README.md",
        },
        "physics": {
            "source_of_truth": "CrossSectionDescription.md",
            "emission": "normalized leading-order Sauter K-shell kernel, oxygen K shell, binding energy 0.5431 keV",
            "transport": "Joy single-scattering Monte Carlo in dimethyl ether at 800 mbar",
            "readout": "68 um/sqrt(cm) diffusion, exponential gain, 50 um hexagonal pixels, moments analysis",
            "gas_and_readout_values": "arXiv:2107.05496, Tables 1 and 2",
            "cloud_mapping": "r^3 proportional to the normalized density, filled uniformly with sampled electrons",
            "polarization_degree": "each photon is either fully polarized along the EVPA or has its own random direction",
        },
        "colors": {"pink": "electric field of the X-rays", "gold": "electrons and their charge", "cyan": "measured angles"},
        "artifact_count": len(records),
        "artifact_bytes": sum(int(record["bytes"]) for record in records),
        "files": records,
    }
    path = ROOT / "render_manifest.json"
    staged = path.with_suffix(".part.json")
    staged.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(staged, path)
    return path


if __name__ == "__main__":
    print(write_manifest())
