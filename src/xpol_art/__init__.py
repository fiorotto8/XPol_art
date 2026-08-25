"""Physics-first building blocks for artistic X-ray polarimetry visuals."""

from .frames import photon_frame, rotate_lab_to_local, rotate_local_to_lab
from .interaction import (
    OXYGEN_K_BINDING_KEV,
    photoelectron_kinetic_energy,
    sample_conditional_interaction_depths,
)
from .physics import (
    ME_C2_KEV,
    TWO_PI,
    electron_lorentz_factors,
    electron_speed_beta,
    polarization_to_stokes,
    reconstructed_azimuth_density,
    rotate_stokes_passive,
    sauter_density,
    sauter_local_analyzing_power,
    sauter_modal_polar_angle,
    sauter_normalization,
    sauter_polar_marginal,
    sauter_w0,
    sauter_w1,
    stokes_to_polarization,
)
from .sampling import (
    invert_cos2_azimuth_cdf,
    sample_reconstructed_azimuths,
    sample_sauter_k,
    sample_sauter_mu_phi,
)
from .response import (
    gaussian_angular_resolution_sigma,
    sauter_intrinsic_analyzing_power,
    smear_axial_azimuths,
)

__all__ = [
    "ME_C2_KEV",
    "OXYGEN_K_BINDING_KEV",
    "TWO_PI",
    "electron_lorentz_factors",
    "electron_speed_beta",
    "invert_cos2_azimuth_cdf",
    "gaussian_angular_resolution_sigma",
    "photon_frame",
    "photoelectron_kinetic_energy",
    "polarization_to_stokes",
    "reconstructed_azimuth_density",
    "rotate_lab_to_local",
    "rotate_local_to_lab",
    "rotate_stokes_passive",
    "sample_reconstructed_azimuths",
    "sample_conditional_interaction_depths",
    "sample_sauter_k",
    "sample_sauter_mu_phi",
    "sauter_density",
    "sauter_intrinsic_analyzing_power",
    "sauter_local_analyzing_power",
    "sauter_modal_polar_angle",
    "sauter_normalization",
    "sauter_polar_marginal",
    "sauter_w0",
    "sauter_w1",
    "stokes_to_polarization",
    "smear_axial_azimuths",
]
