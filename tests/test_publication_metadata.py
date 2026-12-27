from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
import yaml

from scripts import export_manifest
from scripts.release_inventory import EXPECTED_RELEASE_PATHS
from visualization.story import LOOPS, NAMES, SHOTS, STILL_SECONDS, degree, energy_kev, readout


ROOT = Path(__file__).resolve().parents[1]


def test_release_version_is_consistent() -> None:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    manifest = json.loads((ROOT / "render_manifest.json").read_text(encoding="utf-8"))
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert manifest["project_version"] == version == citation["version"]
    assert {record["path"] for record in manifest["files"]} == set(EXPECTED_RELEASE_PATHS)
    assert f"## [{version}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_release_holds_one_figure_and_two_clip_pairs_per_shot() -> None:
    assert len(NAMES) == 6 and [name[0] for name in NAMES] == list("123456")
    assert len(EXPECTED_RELEASE_PATHS) == len(set(EXPECTED_RELEASE_PATHS)) == 6 + 2 * 2 * 6
    for name in NAMES:
        assert f"animations/landscape/480p30/{name}.webp" in EXPECTED_RELEASE_PATHS


def test_captions_are_ordered_and_stay_inside_their_shot() -> None:
    for name, (duration, captions) in SHOTS.items():
        clock = 0.0
        for start, end, text in captions:
            assert clock <= start < end <= duration and text
            assert max(map(len, text.split("\n"))) <= 85          # one line of a 16:9 frame
            assert (end - start) >= 0.18 * len(text.split())      # time to read it
            clock = end
        assert 0 <= STILL_SECONDS[name] < duration


def test_number_on_screen_follows_the_drawn_quantity() -> None:
    assert energy_kev(0) == 6.0 and energy_kev(15) == pytest.approx(50.0)
    assert degree(0) == degree(SHOTS["6_polarization_degree"][0]) == 1.0
    assert min(degree(t / 10) for t in range(141)) == 0.0
    assert readout("2_emission_cloud", 14.0) == "50 keV" and readout("6_polarization_degree", 7.0) == "0%"
    assert set(LOOPS) == {"5_polarization_angle", "6_polarization_degree"}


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


def test_manifest_writer_rejects_an_incomplete_release(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(export_manifest, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError, match="incomplete release manifest"):
        export_manifest.write_manifest()
