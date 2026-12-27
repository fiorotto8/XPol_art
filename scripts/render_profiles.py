"""Output contracts shared by renderers, previews, and release verification."""

from dataclasses import dataclass
from pathlib import Path
import json
import subprocess

from visualization.story import SHOTS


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
WEBP_FPS = 20
WEBP_SIZES = {"landscape": (640, 360), "vertical": (360, 640)}
PROFILES = {
    "landscape": RenderProfile((1920, 1080), (854, 480), "animations/landscape/480p30", "render_manifest.json"),
    "vertical": RenderProfile((1080, 1920), (480, 854), "animations/vertical/480p30", "render_manifest.json"),
}

DURATIONS = {name: shot[0] for name, shot in SHOTS.items()}


def expected_frames(name: str, fps: int) -> int:
    return round(DURATIONS[name] * fps)


def validate_encoded_video(path: Path, *, size: tuple[int, int], fps: int,
                           expected_frames: int) -> None:
    """Check a staged encode before the renderer replaces a completed file."""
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
