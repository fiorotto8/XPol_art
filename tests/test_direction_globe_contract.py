from __future__ import annotations

import math

import numpy as np
import pytest

from visualization.scenes import direction_globe_mesh

# Import the orchestration module after PyVista/VTK has initialized.  The
# renderer intentionally clears DISPLAY on import to select EGL for long WSL
# renders; doing that before VTK initializes can interfere with pytest's
# file-descriptor capture on this distro build.
import scripts.render_all as render_all


def test_direction_globe_has_constant_radius_and_finite_peak_normalized_density() -> None:
    center = np.array((0.37, -0.24, 0.18))
    radius = 1.73
    mesh = direction_globe_mesh(
        10.0,
        polarization=1.0,
        evpa_rad=math.radians(28.0),
        center=tuple(center),
        radius=radius,
        theta_resolution=19,
        phi_resolution=36,
        photon_direction=(0.3, -0.4, -0.8),
        transverse_reference=(1.0, 0.2, 0.1),
    )

    distances = np.linalg.norm(mesh.points - center, axis=1)
    np.testing.assert_allclose(distances, radius, atol=8.0e-16)

    relative_density = np.asarray(mesh["relative_density"])
    assert np.all(np.isfinite(relative_density))
    assert np.min(relative_density) >= 0.0
    assert np.max(relative_density) == pytest.approx(1.0, abs=2.0e-15)
    assert np.any(relative_density < 0.25)


def test_unpolarized_direction_globe_density_is_phi_invariant() -> None:
    theta_resolution = 23
    phi_resolution = 48
    mesh = direction_globe_mesh(
        80.0,
        polarization=0.0,
        evpa_rad=1.17,  # Physically ignored when P_L = 0.
        theta_resolution=theta_resolution,
        phi_resolution=phi_resolution,
    )
    density = np.asarray(mesh["relative_density"]).reshape(
        theta_resolution, phi_resolution
    )

    np.testing.assert_allclose(np.ptp(density, axis=1), 0.0, atol=2.0e-15)


@pytest.mark.parametrize("polarization", [1.0, 0.0])
def test_energy_volume_paths_suppress_line_cues_and_show_readout_shadow(
    monkeypatch: pytest.MonkeyPatch,
    polarization: float,
) -> None:
    calls: list[tuple[float, dict[str, object]]] = []
    sentinel = np.zeros((18, 32, 3), dtype=np.uint8)

    def fake_cross_section_frame(
        photon_energy_keV: float,
        **kwargs: object,
    ) -> np.ndarray:
        calls.append((photon_energy_keV, kwargs))
        return sentinel

    monkeypatch.setattr(render_all, "cross_section_frame", fake_cross_section_frame)
    result = render_all._energy_frame(
        0.43,
        (32, 18),
        polarization=polarization,
    )

    assert result is sentinel
    assert len(calls) == 1
    energy, options = calls[0]
    assert 5.0 <= energy <= 100.0
    assert options["polarization"] == polarization
    assert options["sample_direction_count"] == 0
    assert options["show_angular_cues"] is False
    assert options["show_readout_shadow"] is True
