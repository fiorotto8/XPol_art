from __future__ import annotations

from pathlib import Path

from PIL import Image

from scripts import generate_gif_previews as previews


def test_preview_profile_is_bounded_and_restrained() -> None:
    assert previews.GIF_MAX_SIZE == (854, 480)
    assert previews.GIF_FPS == 30
    assert previews.GIF_MAX_COLORS <= 128
    assert previews.GIF_DITHER == "bayer"
    assert previews.GIF_BAYER_SCALE >= 4
    assert "force_original_aspect_ratio=decrease" in previews._scale_filter()


def test_inspect_gif_fully_reports_an_infinite_animation(tmp_path: Path) -> None:
    path = tmp_path / "preview.gif"
    frames = [
        Image.new("RGB", (16, 8), color)
        for color in ((10, 20, 30), (30, 20, 10), (20, 30, 10))
    ]
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=(30, 30, 40),
        loop=0,
    )

    assert previews.inspect_gif(path) == {
        "format": "GIF",
        "width": 16,
        "height": 8,
        "frames": 3,
        "duration_ms": 100,
        "loop": 0,
        "approx_fps": 30.0,
    }
