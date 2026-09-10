"""Output contracts shared by renderers, previews, and release verification."""

from dataclasses import dataclass
from pathlib import Path
import json
import subprocess


@dataclass(frozen=True)
class RenderProfile:
    size: tuple[int, int]
    preview_size: tuple[int, int]
    directory: str
    manifest: str

    @property
    def master_directory(self) -> str:
        return self.directory.replace("480p30", "1080p60")


MASTER_FPS = 60
PREVIEW_FPS = 30
PROFILES = {
    "landscape": RenderProfile((1920, 1080), (854, 480), "animations/landscape/480p30", "render_manifest.json"),
    "vertical": RenderProfile((1080, 1920), (480, 854), "animations/vertical/480p30", "render_manifest.json"),
}

# Reference 24 fps timeline, retained to preserve event timing across export rates.
FRAME_COUNTS = dict(zip((
    "energy_evolution", "energy_evolution_unpolarized",
    "energy_evolution_direction_globe", "energy_evolution_direction_globe_unpolarized",
    "photoelectric_interactions", "gas_cell_orbit", "tracks_to_modulation_animation",
    "polarization_angle_animation", "polarization_degree_animation",
    "tracks_accumulation", "polarization_degree", "polarization_angle",
), (216, 216, 216, 216, 156, 120, 288, 132, 132, 528, 307, 192)))


DURATIONS = {name: count / 24 for name, count in FRAME_COUNTS.items()}
DURATIONS["polarization_degree"] = 12.8


def expected_frames(name: str, fps: int) -> int:
    return round(DURATIONS[name] * fps)


def output_directory(root: Path, quality: str, requested: Path | None,
                     format_name: str, *, smoke: bool = False) -> Path:
    if requested is not None:
        return Path(requested)
    profile = PROFILES[format_name]
    if quality == "production" and not smoke:
        return root / profile.master_directory
    path = root / "frames" / ("smoke" if smoke else "draft")
    return path / "vertical" if format_name == "vertical" else path


def validate_encoded_video(path: Path, *, size: tuple[int, int], fps: int,
                           expected_frames: int) -> None:
    """Check a staged encode before either renderer replaces a completed file."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_frames", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(result.stdout).get("streams", [])
    expected = dict(codec_name="h264", width=size[0], height=size[1], pix_fmt="yuv420p",
                    r_frame_rate=f"{fps}/1", nb_frames=str(expected_frames))
    if len(streams) != 1 or any(streams[0].get(k) != v for k, v in expected.items()):
        raise RuntimeError(f"encoded-video validation failed for {path}: expected {expected}, found {streams}")
