from __future__ import annotations

from pathlib import Path

from scripts import render_all
from scripts import render_companion_animations as companions


def test_cinematic_drafts_do_not_target_canonical_artifact_directories() -> None:
    assert render_all._render_output_directory("draft", None) == (
        render_all.ROOT / "frames" / "draft"
    )
    assert render_all._render_output_directory("production", None) == render_all.ROOT / "animations/landscape/1080p60"
    assert render_all._render_output_directory("draft", Path("/tmp/preview")) == Path(
        "/tmp/preview"
    )


def test_companion_drafts_and_smoke_renders_are_non_destructive() -> None:
    assert companions._render_output_directory(
        "draft", None, smoke=False
    ) == companions.ROOT / "frames" / "draft"
    assert companions._render_output_directory(
        "production", None, smoke=True
    ) == companions.ROOT / "frames" / "smoke"
    assert companions._render_output_directory(
        "production", None, smoke=False
    ) == companions.ROOT / "animations/landscape/1080p60"
