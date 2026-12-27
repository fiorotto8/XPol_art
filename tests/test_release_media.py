"""Encoding and media contracts, without Blender."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from scripts import render_all, verify_release
from scripts.export_manifest import inspect_webp, validate_video
from scripts.export_previews import export_webp
from scripts.render_profiles import expected_frames

FONT = next((p for p in map(Path, ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf")) if p.is_file()), None)


@pytest.mark.skipif(not (FONT and shutil.which("ffmpeg")), reason="needs FFmpeg and a font")
@pytest.mark.parametrize("name,size", [("6_polarization_degree", (640, 360)), ("1_polarized_source", (360, 640))])
def test_encoder_adds_text_and_keeps_every_frame(tmp_path: Path, name: str, size: tuple[int, int]) -> None:
    frames = tmp_path / "frames"
    frames.mkdir()
    blank = tmp_path / "blank.png"
    Image.new("RGB", size).save(blank)
    for i in range(expected_frames(name, 30)):
        shutil.copy(blank, frames / f"{i:05d}.png")
    movie = tmp_path / "out" / f"{name}.mp4"
    render_all.encode(name, frames, movie, size, 30, FONT, "ultrafast")          # checks size, rate and frame count
    assert [p.name for p in movie.parent.iterdir()] == [movie.name]
    middle = tmp_path / "middle.png"

    subprocess.run(["ffmpeg", "-v", "error", "-ss", "5", "-i", str(movie), "-frames:v", "1", str(middle)], check=True)
    with Image.open(middle) as image:
        gray = image.convert("L")
        number, caption = gray.crop((0, 0, size[0] // 4, size[1] // 8)), gray.crop((0, int(size[1] * 0.85), *size))
        credit = gray.crop((size[0] // 2, 0, size[0], size[1] // 5))
    landscape = size[0] > size[1]
    assert credit.getextrema()[1] > 120
    assert (number.getextrema()[1] > 120) == (caption.getextrema()[1] > 120) == landscape      # portrait has no text but the credit


@pytest.mark.parametrize("changes", [dict(width=1920, height=1080), dict(r_frame_rate="60/1"),
                                     dict(nb_frames="359"), dict(pix_fmt="yuv444p")])
def test_portrait_verifier_rejects_invalid_media(changes: dict) -> None:
    stream = dict(codec_name="h264", width=480, height=854, pix_fmt="yuv420p", r_frame_rate="30/1", nb_frames="360")
    with pytest.raises(ValueError, match="production contract"):
        validate_video(Path("5_polarization_angle.mp4"), {"streams": [stream | changes]}, "vertical")


def test_tracked_inventory_includes_forbidden_masters_for_rejection(monkeypatch: pytest.MonkeyPatch) -> None:
    paths = ("animations/old.mp4", "animations/vertical/1080p60/3_one_photon.mp4", "animations/unexpected/extra.mp4")
    monkeypatch.setattr(verify_release.subprocess, "run",
                        lambda *a, **kw: SimpleNamespace(returncode=0, stdout="\0".join(paths).encode()))
    assert verify_release._tracked_release_artifacts() == set(paths)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs FFmpeg")
def test_webp_preview_is_endless_and_as_long_as_its_shot(tmp_path: Path) -> None:
    movie = tmp_path / "5_polarization_angle.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=854x480:rate=30:duration=12",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(movie)], check=True)
    export_webp(movie, "landscape")
    media = inspect_webp(movie.with_suffix(".webp"), "landscape")
    assert (media["width"], media["height"], media["duration_ms"], media["loop"]) == (640, 360, 12000, 0)
    assert not list(tmp_path.glob("*.part.*"))
    with pytest.raises(ValueError, match="WebP"):
        inspect_webp(movie.with_suffix(".webp"), "vertical")


@pytest.mark.skipif(not (FONT and shutil.which("ffmpeg")), reason="needs FFmpeg and a font")
def test_figures_are_signed(tmp_path: Path) -> None:
    Image.new("RGB", render_all.STILL_SIZE).save(tmp_path / "blank.png")
    render_all.sign(tmp_path / "blank.png", tmp_path / "figures" / "signed.png", FONT)
    with Image.open(tmp_path / "figures" / "signed.png") as image:
        assert image.mode == "RGB" and image.size == render_all.STILL_SIZE
        assert image.crop((1920, 0, 3840, 270)).convert("L").getextrema()[1] > 120


def test_video_record_does_not_depend_on_the_ffmpeg_version(monkeypatch: pytest.MonkeyPatch) -> None:
    report = '{"programs": [], "stream_groups": [], "streams": [{"width": 854}], "format": {"duration": "14.0"}}'
    monkeypatch.setattr(verify_release.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=report))
    assert verify_release._probe_video(Path("x.mp4")) == {
        "streams": [{"width": 854}], "format": {"duration": "14.0"}}
