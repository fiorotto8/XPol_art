#!/usr/bin/env python3
"""Render the cinematic still and animation set.

Examples
--------
Render the eleven stills and nine cinematic animations at 4K/1080p settings::

    PYTHONPATH=src python3 scripts/render_all.py --quality production

Render only one scene while iterating (written under ``frames/draft``)::

    PYTHONPATH=src python3 scripts/render_all.py --quality draft --only hero

Frames are streamed directly to ffmpeg.  A sibling ``.part.mp4`` is atomically
promoted to the requested master only after a successful encode.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for entry in (str(ROOT), str(SRC)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
# WSLg's shared X server is fragile under long off-screen sequences.  This VTK
# build has a tested EGL backend, so production renders intentionally avoid the
# ambient DISPLAY unless a developer explicitly opts back in.
if os.environ.get("XPOL_ART_USE_DISPLAY") != "1":
    os.environ.pop("DISPLAY", None)

from visualization.art_style import write_png  # noqa: E402
from visualization.scenes import (  # noqa: E402
    accumulation_frame,
    cross_section_frame,
    direction_globe_frame,
    gas_cell_frame,
    hero_frame,
    make_accumulation_data,
    make_interaction_events,
    modulation_angle_frame,
    modulation_degree_frame,
    photoelectric_interaction_frame,
)
from scripts.release_inventory import (  # noqa: E402
    ANIMATION_FPS,
    ANIMATION_NAMES,
    ANIMATION_SIZE,
    CORE_RENDER_NAMES,
    CORE_ANIMATION_NAMES,
    STILL_SIZE,
    STILL_NAMES,
)
from scripts.generate_gif_previews import (  # noqa: E402
    GIF_BAYER_SCALE,
    GIF_DITHER,
    GIF_FPS,
    GIF_MAX_COLORS,
    GIF_MAX_SIZE,
    inspect_gif,
)
from scripts.render_profiles import PROFILES, output_directory, validate_encoded_video  # noqa: E402
from scripts.video_watermark import WATERMARK_TAG, WATERMARK_TEXT, watermark_filter  # noqa: E402


FIGURES = ROOT / "figures"
ANIMATIONS = ROOT / "animations"
TRACKS_TO_MODULATION_SECONDS = 12.0
TRACKS_TO_MODULATION_ACCUMULATION_SECONDS = 9.0
TRACKS_TO_MODULATION_SINGLE_EVENT_FRAMES = 40


def project_version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


def _render_output_directory(
    quality_name: str,
    requested: Path | None,
    format_name: str = "landscape",
) -> Path | None:
    """Keep iterative renders away from the canonical release directories."""
    return output_directory(ROOT, quality_name, requested, format_name)


@dataclass(frozen=True)
class Quality:
    still_size: tuple[int, int]
    hero_size: tuple[int, int]
    video_size: tuple[int, int]
    fps: int
    frame_scale: float
    crf: int


QUALITIES = {
    "draft": Quality((1280, 720), (1920, 1080), (960, 540), 12, 0.30, 22),
    "production": Quality(
        STILL_SIZE, STILL_SIZE, ANIMATION_SIZE, ANIMATION_FPS, 1.0, 17
    ),
}


def _frame_count(seconds: float, quality: Quality) -> int:
    return max(2, int(round(seconds * quality.fps * quality.frame_scale)))


def _progress(index: int, frame_count: int) -> float:
    return index / max(frame_count - 1, 1)


def _tracks_to_modulation_event_count(
    frame_index: int,
    frame_count: int,
    total_event_count: int,
) -> int:
    """Map a rendered frame directly to a monotonic visible event count."""

    if frame_count < 2:
        raise ValueError("frame_count must be at least two")
    if not 0 <= frame_index < frame_count:
        raise ValueError("frame_index must be within the animation")
    if total_event_count < 1:
        raise ValueError("total_event_count must be positive")

    hold_start = int(
        round(
            frame_count
            * TRACKS_TO_MODULATION_ACCUMULATION_SECONDS
            / TRACKS_TO_MODULATION_SECONDS
        )
    )
    hold_start = int(np.clip(hold_start, 1, frame_count - 1))
    if frame_index >= hold_start:
        return total_event_count

    # Evaluate the original 24 fps event schedule in continuous time. At 60 fps
    # the first forty events still occupy 40/24 seconds, followed by the same
    # nine-second accumulation and three-second hold.
    reference_frame = frame_index * 216 / hold_start
    if reference_frame < TRACKS_TO_MODULATION_SINGLE_EVENT_FRAMES:
        return min(int(reference_frame) + 1, total_event_count)
    initial_count = min(TRACKS_TO_MODULATION_SINGLE_EVENT_FRAMES, total_event_count)
    return initial_count + int(
        (total_event_count - initial_count) * (reference_frame - 39) / (216 - 39)
    )


class RawVideoEncoder:
    def __init__(self, path: Path, size: tuple[int, int], fps: int, crf: int) -> None:
        self.path = path
        self.temporary_path = path.with_name(f"{path.stem}.part{path.suffix}")
        self.size = size
        self.path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{size[0]}x{size[1]}",
            "-framerate",
            str(fps),
            "-i",
            "-",
            "-an",
            "-vf",
            watermark_filter(size),
            "-metadata",
            f"comment={WATERMARK_TAG}",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(self.temporary_path),
        ]
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    def write(self, frame: np.ndarray) -> None:
        expected = (self.size[1], self.size[0], 3)
        if frame.shape != expected or frame.dtype != np.uint8:
            raise ValueError(f"Expected uint8 frame {expected}, received {frame.shape} {frame.dtype}")
        if self.process.stdin is None:
            raise RuntimeError("ffmpeg stdin is unavailable")
        self.process.stdin.write(np.ascontiguousarray(frame).tobytes())

    def finish(self, *, promote: bool = True) -> Path:
        """Close the encoder and optionally promote its completed staging file."""
        if self.process.stdin is not None:
            self.process.stdin.close()
            self.process.stdin = None
        stderr = self.process.stderr.read().decode("utf-8", errors="replace") if self.process.stderr else ""
        return_code = self.process.wait()
        if return_code != 0:
            self.temporary_path.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg failed with code {return_code}:\n{stderr}")
        if promote:
            os.replace(self.temporary_path, self.path)
            return self.path
        return self.temporary_path

    def abort(self) -> None:
        """Stop an incomplete encode without touching an earlier valid master."""
        if self.process.stdin is not None:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
            self.process.stdin = None
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.temporary_path.unlink(missing_ok=True)


def render_still(
    name: str,
    quality: Quality,
    output_dir: Path | None = None,
) -> Path:
    size = quality.hero_size if name == "hero" else quality.still_size
    path = (FIGURES if output_dir is None else Path(output_dir)) / f"{name}.png"
    if name == "cross_section_02kev":
        image = cross_section_frame(2.0, size=size)
    elif name == "cross_section_10kev":
        image = cross_section_frame(10.0, size=size)
    elif name == "cross_section_80kev":
        image = cross_section_frame(80.0, size=size)
    elif name == "direction_globe_polarized":
        image = direction_globe_frame(
            10.0,
            size=size,
            polarization=1.0,
            orbit=-math.radians(66.0),
        )
    elif name == "direction_globe_unpolarized":
        image = direction_globe_frame(
            10.0,
            size=size,
            polarization=0.0,
            orbit=-math.radians(66.0),
        )
    elif name == "photoelectric_interaction":
        image = photoelectric_interaction_frame(0.655, size=size)
    elif name == "gas_cell_polarimeter":
        image = gas_cell_frame(size=size)
    elif name == "tracks_to_modulation":
        image = accumulation_frame(1.0, size=size, data=make_accumulation_data())
    elif name == "polarization_angle_phase":
        image = modulation_angle_frame(0.31, size=size)
    elif name == "polarization_degree_amplitude":
        image = modulation_degree_frame(0.82, size=size)
    elif name == "hero":
        image = hero_frame(size=size)
    else:
        raise KeyError(name)
    write_png(path, image)
    return path


def _energy_sweep_state(progress: float) -> tuple[float, float]:
    # Short holds establish the detector frame before and after the sweep.
    sweep = float(np.clip((progress - 0.12) / 0.76, 0.0, 1.0))
    sweep = sweep * sweep * (3.0 - 2.0 * sweep)
    log_energy = math.log(5.0) + (math.log(100.0) - math.log(5.0)) * sweep
    energy = math.exp(log_energy)
    camera_sweep = progress * progress * (3.0 - 2.0 * progress)
    orbit = -math.radians(44.0) * camera_sweep
    return energy, orbit


def _energy_frame(
    progress: float,
    size: tuple[int, int],
    *,
    polarization: float,
) -> np.ndarray:
    energy, orbit = _energy_sweep_state(progress)
    return cross_section_frame(
        energy,
        size=size,
        polarization=polarization,
        evpa_rad=math.radians(28.0),
        orbit=orbit,
        sample_direction_count=0,
        show_angular_cues=False,
        show_readout_shadow=True,
    )


def _direction_globe_energy_frame(
    progress: float,
    size: tuple[int, int],
    *,
    polarization: float,
) -> np.ndarray:
    energy, volume_orbit = _energy_sweep_state(progress)
    # A wider arc reveals both antipodal bright sectors on the direction globe.
    orbit = math.radians(8.0) + 1.8 * volume_orbit
    return direction_globe_frame(
        energy,
        size=size,
        polarization=polarization,
        evpa_rad=math.radians(28.0),
        orbit=orbit,
    )


def render_animation(
    name: str,
    quality: Quality,
    output_dir: Path | None = None,
) -> Path:
    size = quality.video_size
    data_accumulation = None
    data_interactions = None
    if name == "energy_evolution":
        seconds = 9.0
        frame_function: Callable[[float], np.ndarray] = lambda p: _energy_frame(
            p, size, polarization=1.0
        )
    elif name == "energy_evolution_unpolarized":
        seconds = 9.0
        frame_function = lambda p: _energy_frame(p, size, polarization=0.0)
    elif name == "energy_evolution_direction_globe":
        seconds = 9.0
        frame_function = lambda p: _direction_globe_energy_frame(
            p, size, polarization=1.0
        )
    elif name == "energy_evolution_direction_globe_unpolarized":
        seconds = 9.0
        frame_function = lambda p: _direction_globe_energy_frame(
            p, size, polarization=0.0
        )
    elif name == "photoelectric_interactions":
        seconds = 6.5
        data_interactions = make_interaction_events()
        frame_function = lambda p: photoelectric_interaction_frame(p, size=size, events=data_interactions)
    elif name == "gas_cell_orbit":
        seconds = 5.0
        frame_function = lambda p: gas_cell_frame(
            size=size,
            orbit=0.18 * math.sin(2.0 * math.pi * p),
        )
    elif name == "tracks_to_modulation_animation":
        seconds = TRACKS_TO_MODULATION_SECONDS
        data_accumulation = make_accumulation_data()
        frame_function = None
    elif name == "polarization_angle_animation":
        seconds = 5.5
        frame_function = lambda p: modulation_angle_frame(p, size=size)
    elif name == "polarization_degree_animation":
        seconds = 5.5
        frame_function = lambda p: modulation_degree_frame(p, size=size)
    else:
        raise KeyError(name)

    frame_count = _frame_count(seconds, quality)
    profile = PROFILES["vertical" if size[1] > size[0] else "landscape"]
    path = (ROOT / profile.master_directory if output_dir is None else Path(output_dir)) / f"{name}.mp4"
    encoder = RawVideoEncoder(path, size, quality.fps, quality.crf)
    started = time.monotonic()
    held_frame = None
    try:
        for index in range(frame_count):
            progress = _progress(index, frame_count)
            if held_frame is not None:
                frame = held_frame
            elif size[1] > size[0]:
                from visualization.portrait_scenes import portrait_frame
                visible = (
                    _tracks_to_modulation_event_count(index, frame_count, len(data_accumulation.phis))
                    if data_accumulation is not None else None
                )
                frame = portrait_frame(
                    name, progress, size=size, energy_state=_energy_sweep_state(progress),
                    accumulation_data=data_accumulation, visible_event_count=visible,
                    interaction_events=data_interactions,
                )
            elif data_accumulation is None:
                assert frame_function is not None
                frame = frame_function(progress)
            else:
                visible_event_count = _tracks_to_modulation_event_count(
                    index,
                    frame_count,
                    len(data_accumulation.phis),
                )
                frame = accumulation_frame(
                    min(
                        progress
                        * TRACKS_TO_MODULATION_SECONDS
                        / TRACKS_TO_MODULATION_ACCUMULATION_SECONDS,
                        1.0,
                    ),
                    size=size,
                    data=data_accumulation,
                    visible_event_count=visible_event_count,
                )
            if data_accumulation is not None and _tracks_to_modulation_event_count(
                index, frame_count, len(data_accumulation.phis)
            ) == len(data_accumulation.phis):
                held_frame = frame
            encoder.write(frame)
            if index == 0 or (index + 1) % max(1, frame_count // 10) == 0:
                elapsed = time.monotonic() - started
                print(
                    f"  {name}: {index + 1:4d}/{frame_count} frames  {elapsed:6.1f}s",
                    flush=True,
                )
    except BaseException:
        encoder.abort()
        raise
    else:
        staged = encoder.finish(promote=False)
        try:
            validate_encoded_video(staged, size=size, fps=quality.fps, expected_frames=frame_count)
            os.replace(staged, path)
        except BaseException:
            staged.unlink(missing_ok=True)
            raise
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_manifest() -> Path:
    from scripts.export_manifest import collect_release
    records = collect_release(ROOT)
    manifest = {
        "manifest_schema_version": 3,
        "project_version": project_version(),
        "animation_watermark": {
            "text": WATERMARK_TEXT,
            "implementation": "scripts/video_watermark.py; shared video encoder",
            "gif_source": "watermarked same-stem MP4",
        },
        "generators": {
            "cinematic_set": [f"scripts/render_all.py --format {o} --quality production --no-manifest" for o in PROFILES],
            "companion_statistical_views": [f"scripts/render_companion_animations.py --format {o} --quality production" for o in PROFILES],
            "preview_exports": [f"scripts/export_previews.py --format {o}" for o in PROFILES],
        },
        "distributed_animation_profile": {
            "fps": 30, "codec": "h264", "pixel_format": "yuv420p",
            "sizes": {o: list(p.preview_size) for o, p in PROFILES.items()},
            "directories": {o: p.directory for o, p in PROFILES.items()},
            "source": "native 1080p60 MP4 masters, kept local and excluded from Git",
        },
        "gif_preview_profile": {
            "source": "same-stem 480p30 MP4 derived from native 1080p60 master",
            "sizes": {name: list(profile.preview_size) for name, profile in PROFILES.items()},
            "target_fps": GIF_FPS,
            "loop": "infinite",
            "palette_max_colors": GIF_MAX_COLORS,
            "palette_stats_mode": "diff",
            "dither": GIF_DITHER,
            "bayer_scale": GIF_BAYER_SCALE,
        },
        "artifact_count": len(records),
        "artifact_bytes": sum(int(record["bytes"]) for record in records),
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
        "physics_source_of_truth": "CrossSectionDescription.md",
        "angular_model": "normalized leading-order Sauter K-shell kernel",
        "element_shell": "oxygen K shell",
        "binding_energy_keV": 0.5431,
        "surface_mapping": "r^3 proportional to normalized W=(1/sigma) d sigma/d Omega",
        "direction_globe_mapping": (
            "fixed radius represents direction only; color and brightness encode "
            "the frame-normalized microscopic Sauter W(theta,phi)"
        ),
        "readout_shadow_mapping": (
            "band width encodes the true normalized azimuth marginal integral "
            "W d(cos theta), with no detector-response attenuation"
        ),
        "coordinate_convention": {
            "physics_local_frame": {
                "photon": "+z",
                "evpa_zero": "+x",
                "e2": "+y",
                "photoelectric_maximum": "parallel to EVPA",
            },
            "visible_lab_frame": {
                "photon": "-z, entering from the top",
                "e1": "+x",
                "e2": "-y",
                "basis": "diag(1,-1,-1), a proper right-handed rotation",
                "entrance": "+z face",
                "readout": "-z face at the bottom",
            },
        },
        "detector_response": {
            "status": "illustrative, kept separate from microscopic Sauter emission",
            "accumulation_mu100": 0.48,
            "accumulation_input_polarization": 1.0,
            "accumulation_response_note": (
                "At 6 keV the 100%-polarized Sauter azimuth is essentially fully "
                "modulated; the declared Gaussian angular response reduces the "
                "reconstructed second harmonic to mu100=0.48. The displayed flat "
                "pedestal is a response decomposition, not an unpolarized photon population."
            ),
            "angle_degree_mu100": 0.52,
            "companion_views": {
                "status": "native intrinsic-Sauter statistical views",
                "tracks_accumulation": (
                    "true microscopic initial directions; no detector blur"
                ),
                "degree_and_angle": (
                    "fixed latent events preserve identity during coherent "
                    "amplitude and phase motion"
                ),
            },
        },
        "companion_master_provenance": {
            "generator": "scripts/render_companion_animations.py --quality production",
            "binding_energy_keV": 0.5431,
            "sampling": "canonical Sauter model with fixed deterministic latent events",
            "render_contract": "native 1080p60 local MP4; 480p30 MP4/GIF distributed in both orientations",
        },
        "photoelectric_interaction_sequence": {
            "renderer": "visualization.scenes.photoelectric_interaction_frame",
            "release_name": "photoelectric_interactions",
            "event_seed": 830,
        },
        "animation_timing_seconds": {
            "energy_evolution": 9.0,
            "energy_evolution_unpolarized": 9.0,
            "energy_evolution_direction_globe": 9.0,
            "energy_evolution_direction_globe_unpolarized": 9.0,
            "photoelectric_interactions": 6.5,
            "tracks_to_modulation": {
                "total": 12.0,
                "accumulation": 9.0,
                "final_hold": 3.0,
            },
            "tracks_accumulation": 22.0,
            "polarization_degree": 12.8,
            "polarization_angle": 8.0,
        },
        "rates": "not visualized; no unevaluated absolute photoelectric-rate scaling used",
        "validity_note": (
            "The 2.0 keV oxygen-K frame has Te=1.4569 keV and beta about 0.075; "
            "it illustrates the dipole-limit extrapolation below the quoted beta>0.1 "
            "formal Sauter domain and is not a precision near-threshold claim."
        ),
        "files": records,
    }
    path = ROOT / "render_manifest.json"
    staged = path.with_suffix(".part.json")
    staged.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.replace(staged, path)
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=tuple(PROFILES), default="landscape")
    parser.add_argument("--quality", choices=tuple(QUALITIES), default="production")
    parser.add_argument(
        "--only",
        action="append",
        choices=CORE_RENDER_NAMES,
        help="Render only this item; repeat the option to select several.",
    )
    parser.add_argument("--manifest-only", action="store_true")
    parser.add_argument("--no-manifest", action="store_true",
                        help="Compatibility option; manifests are now written explicitly with --manifest-only after preview export")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Write selected renders outside the canonical figures/ and animations/ "
            "directories. Draft renders default to frames/draft/."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.manifest_only:
        print(write_manifest())
        return 0
    quality = QUALITIES[args.quality]
    if args.quality == "production" or args.format == "vertical":
        quality = replace(quality, video_size=PROFILES[args.format].size if args.quality == "production" else PROFILES[args.format].preview_size,
                          fps=60 if args.quality == "production" else 30, frame_scale=1.0)
    selected = tuple(args.only) if args.only else (CORE_ANIMATION_NAMES if args.format == "vertical" else CORE_RENDER_NAMES)
    if args.format == "vertical" and any(name in STILL_NAMES for name in selected):
        raise ValueError("vertical format supports animations only")
    output_dir = _render_output_directory(args.quality, args.output_dir, args.format)
    for name in selected:
        started = time.monotonic()
        print(f"Rendering {name} [{args.quality}]", flush=True)
        path = (
            render_still(name, quality, None if args.quality == "production" and args.output_dir is None else output_dir)
            if name in STILL_NAMES
            else render_animation(name, quality, output_dir)
        )
        try:
            display_path = path.relative_to(ROOT)
        except ValueError:
            display_path = path
        print(
            f"  wrote {display_path} in {time.monotonic() - started:.1f}s",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
