from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from scripts import render_companion_animations as companions


def test_companion_data_uses_canonical_oxygen_shell_and_beam_angle() -> None:
    data = companions.make_companion_data(512, seed=23)

    assert data.photon_energy_keV == pytest.approx(6.0)
    assert data.kinetic_energy_keV == pytest.approx(5.4569)
    np.testing.assert_allclose(data.theta, np.arccos(data.mu), atol=2.0e-15)
    assert np.all(data.radius_inner < data.radius_outer)
    radius_center = 0.5 * (data.radius_inner + data.radius_outer)
    assert np.corrcoef(data.theta, radius_center)[0, 1] > 0.999


def test_fixed_latents_reproduce_degree_amplitude_and_phase() -> None:
    data = companions.make_companion_data(30_000, seed=29)
    psi = 0.37

    for polarization in (0.0, 0.45, 1.0):
        phi = companions.degree_azimuths(data, polarization, psi)
        harmonic = 2.0 * np.mean(np.exp(2.0j * phi))
        expected = (
            polarization
            * data.ensemble_analyzing_power
            * np.exp(2.0j * psi)
        )
        assert harmonic == pytest.approx(expected, abs=1.5e-2)


def test_angle_animation_is_a_coherent_axial_rotation() -> None:
    data = companions.make_companion_data(1024, seed=31)
    delta = 0.61
    zero = companions.angle_azimuths(data, 0.0)
    rotated = companions.angle_azimuths(data, delta)
    residual = np.angle(np.exp(1.0j * (rotated - zero - delta)))

    np.testing.assert_allclose(residual, 0.0, atol=1.0e-14)
    np.testing.assert_allclose(
        np.exp(2.0j * companions.angle_azimuths(data, math.pi)),
        np.exp(2.0j * zero),
        atol=2.0e-14,
    )


def test_companion_frame_and_timing_contracts() -> None:
    frame = companions.render_companion_frame(
        "polarization_degree",
        0.0,
        size=(640, 360),
        event_count=300,
    )

    assert frame.shape == (360, 640, 3)
    assert frame.dtype == np.uint8
    assert companions.degree_polarization(0.0) == 0.0
    assert companions.degree_polarization(1.0) == 0.0
    assert companions.track_event_count(1.0 / 22.0, 6000) == 0
    assert companions.track_event_count(18.0 / 22.0, 6000) == 6000
    assert companions.track_event_count(1.0, 6000) == 6000


def test_production_contract_is_cinematic_and_durations_are_preserved() -> None:
    production = companions.QUALITIES["production"]

    assert production.size == (1920, 1080)
    assert production.fps == 60
    assert companions._DURATION_SECONDS == {
        "tracks_accumulation": 22.0,
        "polarization_degree": 12.8,
        "polarization_angle": 8.0,
    }
    assert {
        name: companions._frame_count(name, production, smoke=False)
        for name in companions.ANIMATION_NAMES
    } == {
        "tracks_accumulation": 1320,
        "polarization_degree": 768,
        "polarization_angle": 480,
    }


def test_presentation_timelines_are_smooth_monotonic_and_deterministic() -> None:
    progress = np.linspace(0.0, 1.0, 241)
    counts = np.asarray(
        [companions.track_event_count(float(value), 6000) for value in progress]
    )
    angles = np.asarray(
        [companions.angle_evpa(float(value)) for value in progress]
    )

    assert counts[0] == 0
    assert counts[-1] == 6000
    assert np.all(np.diff(counts) >= 0)
    assert angles[0] == 0.0
    assert angles[-1] == pytest.approx(math.pi)
    assert np.all(np.diff(angles) >= 0.0)
    assert companions.angle_evpa(0.01) < 0.01 * math.pi
    assert companions.angle_evpa(0.99) > 0.99 * math.pi


def test_accumulation_hides_low_count_estimates_and_keeps_visible_tracks() -> None:
    data, phi = companions.make_track_data(80, seed=41)
    scene = companions.StatisticalScene(
        data,
        size=(640, 360),
        visible_event_limit=12,
    )
    common = {
        "polarization": 1.0,
        "evpa_rad": 0.0,
        "title": "test",
        "subtitle": "test",
        "badge": "test",
        "inferred_evpa": True,
    }
    try:
        scene.update(phi[:12], shown_event_count=12, **common)
        early_segments = np.asarray(scene.strokes.get_segments())
        assert scene.evpa_artist is None
        assert any(
            "withheld" in artist.get_text() for artist in scene.right.texts
        )

        scene.update(phi[:60], shown_event_count=60, **common)
        later_segments = np.asarray(scene.strokes.get_segments())
        np.testing.assert_allclose(later_segments, early_segments, atol=0.0)
        assert scene.evpa_artist is not None
    finally:
        scene.close()


def test_failed_staged_validation_preserves_existing_master(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    master = tmp_path / "master.mp4"
    staged = tmp_path / "master.part.mp4"
    master.write_bytes(b"existing valid master")

    class FakeEncoder:
        def finish(self, *, promote: bool = True) -> Path:
            assert not promote
            staged.write_bytes(b"unvalidated candidate")
            return staged

    def reject(*args: object, **kwargs: object) -> None:
        raise RuntimeError("probe mismatch")

    monkeypatch.setattr(companions, "_validate_video", reject)
    with pytest.raises(RuntimeError, match="probe mismatch"):
        companions._finish_validated_video(
            FakeEncoder(),  # type: ignore[arg-type]
            master,
            size=(1920, 1080),
            fps=24,
            expected_frames=4,
        )

    assert master.read_bytes() == b"existing valid master"
    assert not staged.exists()


def test_companion_renderer_has_no_legacy_physics_import_or_binding() -> None:
    source = companions.__file__
    assert source is not None
    text = Path(source).read_text(encoding="utf-8")

    assert "from physics" not in text
    assert "import physics" not in text
    assert "0.529" not in text
    assert "OXYGEN_K_BINDING_KEV" in text
