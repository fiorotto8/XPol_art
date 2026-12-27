"""Captions, numbers on screen and encoding, without Blender."""
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import render
from visualization.story import NAMES, SHOTS, STILL_SECONDS, degree, energy_kev, readout

FONT = next((p for p in map(Path, ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf")) if p.is_file()), None)
needs_ffmpeg = pytest.mark.skipif(not (FONT and shutil.which("ffmpeg")), reason="needs FFmpeg and a font")


def gray(path, size, second=0):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(second), "-i", str(path), "-frames:v", "1",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0])


def blank(path, size, *options):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s={}x{}:r=30".format(*size), *options, str(path)], check=True)


def test_captions_are_in_order_and_long_enough_to_read():
    for name, (duration, captions) in SHOTS.items():
        clock = 0.0
        for start, end, text in captions:
            assert clock <= start < end <= duration
            assert max(map(len, text.split("\n"))) <= 85          # one line of a 16:9 frame
            assert end - start >= 0.18 * len(text.split())
            clock = end
        assert 0 <= STILL_SECONDS[name] < duration


def test_number_on_screen_follows_the_drawn_quantity():
    assert energy_kev(0) == 6.0 and energy_kev(15) == pytest.approx(50.0)
    assert degree(0) == degree(14) == 1.0 and degree(7) == 0.0
    assert readout("2_emission_cloud", 14.0) == "50 keV" and readout("6_polarization_degree", 7.0) == "0%"


@needs_ffmpeg
@pytest.mark.parametrize("name,size", [("6_polarization_degree", (640, 360)), ("1_polarized_source", (360, 640))])
def test_clips_are_signed_and_only_landscape_has_captions(tmp_path, name, size):
    count = round(SHOTS[name][0] * 30)
    blank(tmp_path / "%05d.png", size, "-start_number", "0", "-frames:v", str(count))
    movie = tmp_path / "out" / f"{name}.mp4"
    render.encode(name, tmp_path, movie, size, 30, FONT, "ultrafast")
    picture, (width, height) = gray(movie, size, 5), size
    assert picture[:height // 5, width // 2:].max() > 120                                    # credit
    number, caption = picture[:height // 8, :width // 4], picture[int(height * 0.85):]
    assert (number.max() > 120) == (caption.max() > 120) == (width > height)

    (tmp_path / f"{count - 1:05d}.png").unlink()                                           # a lost frame is an error
    before = movie.read_bytes()
    with pytest.raises(RuntimeError, match="frames instead of"):
        render.encode(name, tmp_path, movie, size, 30, FONT, "ultrafast")
    assert movie.read_bytes() == before and len(list(movie.parent.iterdir())) == 1


@needs_ffmpeg
def test_small_clips_and_figures(tmp_path):
    master, small = tmp_path / "master.mp4", tmp_path / "small" / "5_polarization_angle.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=60:d=12", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", str(master)], check=True)
    render.shrink(master, small, "landscape")
    assert gray(small, (854, 480)).any()
    webp = small.with_suffix(".webp").read_bytes()
    frames = webp.split(b"ANMF")[1:]
    assert sum(int.from_bytes(f[16:19], "little") for f in frames) == 12_000                  # milliseconds

    blank(tmp_path / "blank.png", render.STILL_SIZE, "-frames:v", "1")
    render.sign(tmp_path / "blank.png", tmp_path / "signed.png", FONT)
    assert gray(tmp_path / "signed.png", render.STILL_SIZE)[:270, 1920:].max() > 120


def test_readme_shows_every_clip_and_its_links_exist():
    text = (render.ROOT / "README.md").read_text(encoding="utf-8")
    links = [part.split(")")[0] for part in text.split("](")[1:]]
    assert all((render.ROOT / link).exists() for link in links if "://" not in link)
    assert all(f"animations/landscape/480p30/{name}.{kind}" in links for name in NAMES for kind in ("mp4", "webp"))
