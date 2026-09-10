from pathlib import Path

import numpy as np
import pytest

from scripts import render_all, render_companion_animations as companions
from scripts.generate_gif_previews import _scale_filter, inspect_gif
from scripts.render_profiles import PROFILES, FRAME_COUNTS
from scripts.export_manifest import validate_video
from PIL import Image


@pytest.mark.parametrize("quality,smoke,expected", [
    ("production", False, "animations/vertical/1080p60"),
    ("draft", False, "frames/draft/vertical"),
    ("production", True, "frames/smoke/vertical"),
])
def test_vertical_companion_routing_is_isolated(quality, smoke, expected):
    assert companions._render_output_directory(
        quality, None, smoke=smoke, format_name="vertical"
    ) == companions.ROOT / expected
    assert companions._render_output_directory(
        quality, Path("/tmp/review"), smoke=smoke, format_name="vertical"
    ) == Path("/tmp/review")


def test_vertical_cinematic_routing_and_timing():
    assert render_all._render_output_directory("production", None, "vertical") == render_all.ROOT / "animations/vertical/1080p60"
    assert render_all._render_output_directory("draft", None, "vertical") == render_all.ROOT / "frames/draft/vertical"
    counts = [render_all._tracks_to_modulation_event_count(i, FRAME_COUNTS["tracks_to_modulation_animation"], 2000) for i in range(288)]
    assert counts[:40] == list(range(1, 41))
    assert counts[216:] == [2000]*72


@pytest.mark.parametrize("changes", [dict(width=1920, height=1080),
    dict(r_frame_rate="60/1"), dict(nb_frames="269"), dict(pix_fmt="yuv444p")])
def test_portrait_verifier_rejects_invalid_media_even_if_metadata_is_consistent(changes):
    stream = dict(codec_name="h264", width=480, height=854,
                  pix_fmt="yuv420p", r_frame_rate="30/1", nb_frames="270")
    stream.update(changes)
    media = {"streams": [stream]}
    with pytest.raises(ValueError, match="production contract"):
        validate_video(Path("energy_evolution.mp4"), media, "vertical")


def test_tracked_inventory_includes_forbidden_masters_for_rejection(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from scripts import verify_release
    paths = ("animations/energy_evolution.mp4", "animations/vertical/1080p60/energy_evolution.mp4",
             "animations/unexpected/extra.mp4")
    for name in paths:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    monkeypatch.setattr(verify_release, "ROOT", tmp_path)
    monkeypatch.setattr(verify_release.subprocess, "run", lambda *a, **kw:
                        SimpleNamespace(returncode=0, stdout="\0".join(paths).encode()))
    assert verify_release._tracked_release_artifacts() == set(paths)


def test_portrait_gif_dimensions_are_independent(tmp_path):
    path = tmp_path / "preview.gif"
    frames = [Image.new("RGB", (480, 854), c) for c in ("black", "white", "red")]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=(30, 30, 40), loop=0)
    assert inspect_gif(path, PROFILES["vertical"].preview_size)["height"] == 854
    with pytest.raises(ValueError, match="exceeds"):
        inspect_gif(path)
    assert "scale=480:854" in _scale_filter(PROFILES["vertical"].preview_size)


@pytest.mark.parametrize("size", [(540, 960), (480, 854)])
def test_portrait_statistical_layout_preserves_samples_and_separates_axes(size):
    data = companions.make_companion_data(100)
    phi = companions.degree_azimuths(data, 0.5, 0.3)
    before = phi.copy()
    scene = companions.StatisticalScene(data, size=size)
    try:
        scene.update(phi, polarization=0.5, evpa_rad=0.3, title="Degree",
                     subtitle="Coherent events", badge="50%")
        assert scene.left.get_position().y0 > scene.right.get_position().y1
        assert scene.frame().shape == (size[1], size[0], 3)
        np.testing.assert_array_equal(phi, before)
    finally:
        scene.close()
