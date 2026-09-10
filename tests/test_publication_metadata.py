from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
import yaml

import scripts.render_all as render_all
from scripts.release_inventory import (
    ALL_NAMES,
    ANIMATION_CODEC,
    ANIMATION_FPS,
    ANIMATION_FRAME_RATE,
    ANIMATION_GIF_PATHS,
    ANIMATION_NAMES,
    ANIMATION_MP4_PATHS,
    ANIMATION_PIXEL_FORMAT,
    ANIMATION_SIZE,
    COMPANION_ANIMATION_NAMES,
    CORE_ANIMATION_NAMES,
    CORE_RENDER_NAMES,
    EXPECTED_RELEASE_PATHS,
    STILL_SIZE,
    STILL_NAMES,
    STILL_PATHS,
)


ROOT = Path(__file__).resolve().parents[1]

EXPECTED_ARTIFACTS = {
    "figures/cross_section_02kev.png",
    "figures/cross_section_10kev.png",
    "figures/cross_section_80kev.png",
    "figures/direction_globe_polarized.png",
    "figures/direction_globe_unpolarized.png",
    "figures/photoelectric_interaction.png",
    "figures/gas_cell_polarimeter.png",
    "figures/tracks_to_modulation.png",
    "figures/polarization_angle_phase.png",
    "figures/polarization_degree_amplitude.png",
    "figures/hero.png",
    "animations/energy_evolution.mp4",
    "animations/energy_evolution_unpolarized.mp4",
    "animations/energy_evolution_direction_globe.mp4",
    "animations/energy_evolution_direction_globe_unpolarized.mp4",
    "animations/photoelectric_interactions.mp4",
    "animations/gas_cell_orbit.mp4",
    "animations/tracks_to_modulation_animation.mp4",
    "animations/polarization_angle_animation.mp4",
    "animations/polarization_degree_animation.mp4",
    "animations/tracks_accumulation.mp4",
    "animations/polarization_degree.mp4",
    "animations/polarization_angle.mp4",
}
EXPECTED_MP4_ARTIFACTS = {
    f"animations/{orientation}/480p30/{Path(path).name}"
    for path in EXPECTED_ARTIFACTS if path.endswith(".mp4")
    for orientation in ("landscape", "vertical")
}
EXPECTED_GIF_ARTIFACTS = {
    f"{Path(path).with_suffix('')}" + ".gif" for path in EXPECTED_MP4_ARTIFACTS
}
EXPECTED_ARTIFACTS = {p for p in EXPECTED_ARTIFACTS if p.endswith(".png")} | EXPECTED_MP4_ARTIFACTS | EXPECTED_GIF_ARTIFACTS


def test_release_version_is_consistent() -> None:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    manifest = json.loads((ROOT / "render_manifest.json").read_text(encoding="utf-8"))
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    version = project["version"]
    assert version == "1.0.0"
    assert manifest["project_version"] == version
    assert manifest["artifact_count"] == len(EXPECTED_ARTIFACTS)
    assert {record["path"] for record in manifest["files"]} == EXPECTED_ARTIFACTS
    assert citation["version"] == version
    assert f"## [{version}]" in changelog


def test_release_and_renderer_inventories_are_explicit() -> None:
    assert STILL_SIZE == (3840, 2160)
    assert ANIMATION_SIZE == (1920, 1080)
    assert ANIMATION_CODEC == "h264"
    assert ANIMATION_PIXEL_FORMAT == "yuv420p"
    assert ANIMATION_FPS == 60
    assert ANIMATION_FRAME_RATE == "60/1"
    assert len(STILL_NAMES) == 11
    assert len(CORE_ANIMATION_NAMES) == 9
    assert len(COMPANION_ANIMATION_NAMES) == 3
    assert not set(CORE_ANIMATION_NAMES) & set(COMPANION_ANIMATION_NAMES)
    assert ANIMATION_NAMES == CORE_ANIMATION_NAMES + COMPANION_ANIMATION_NAMES
    assert ALL_NAMES == STILL_NAMES + ANIMATION_NAMES
    assert CORE_RENDER_NAMES == STILL_NAMES + CORE_ANIMATION_NAMES
    assert not set(COMPANION_ANIMATION_NAMES) & set(CORE_RENDER_NAMES)
    assert set(ANIMATION_MP4_PATHS) == EXPECTED_MP4_ARTIFACTS
    assert set(ANIMATION_GIF_PATHS) == EXPECTED_GIF_ARTIFACTS
    assert EXPECTED_RELEASE_PATHS == (
        STILL_PATHS + ANIMATION_MP4_PATHS + ANIMATION_GIF_PATHS
    )


def test_creator_and_license_metadata_are_consistent() -> None:
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "render_manifest.json").read_text(encoding="utf-8"))
    author = citation["authors"][0]

    assert author["given-names"] == "Davide"
    assert author["family-names"] == "Fiorina"
    assert author["orcid"] == "https://orcid.org/0000-0002-7104-257X"
    assert author["website"] == "https://fiorotto8.github.io/"
    assert manifest["creator"]["orcid"] == author["orcid"]
    assert citation["license"] == "MIT"
    assert manifest["license_scope"] == {
        "software": "MIT",
        "documentation_and_media": "CC-BY-4.0",
        "details": "LICENSES/README.md",
    }

    mit = (ROOT / "LICENSE").read_text(encoding="utf-8")
    cc_by = (ROOT / "LICENSES/CC-BY-4.0.txt").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 Davide Fiorina" in mit
    assert cc_by.startswith("Attribution 4.0 International\n")


def test_manifest_writer_rejects_an_incomplete_release(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(render_all, "ROOT", tmp_path)
    monkeypatch.setattr(render_all, "FIGURES", tmp_path / "figures")
    monkeypatch.setattr(render_all, "ANIMATIONS", tmp_path / "animations")
    monkeypatch.setattr(render_all, "STILL_NAMES", ("missing_master",))
    monkeypatch.setattr(render_all, "ANIMATION_NAMES", ())

    with pytest.raises(FileNotFoundError, match="incomplete release manifest"):
        render_all.write_manifest()
