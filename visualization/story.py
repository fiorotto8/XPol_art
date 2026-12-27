"""The six shots in story order: length in seconds and landscape captions (start, end, text)."""

SHOTS = {
    "1_polarized_source": (14.0, (
        (0.6, 4.3, "A spinning neutron star fills space with fast electrons and a magnetic field."),
        (4.8, 8.6, "Electrons spiral along the field and shine in X-rays."),
        (9.1, 13.4, "The X-rays' electric field swings across the magnetic field.\nThat direction is the polarization."),
    )),
    "2_emission_cloud": (15.0, (
        (0.4, 2.7, "An atom absorbs an X-ray and throws out an electron."),
        (3.1, 7.0, "Each dot is one electron. Most leave along the swing of the electric field."),
        (7.5, 9.6, "Together they form a cloud: dense means likely."),
        (10.1, 14.5, "At higher energies the cloud leans forward."),
    )),
    "3_one_photon": (12.0, (
        (0.3, 3.4, "An X-ray meets an atom in the detector gas. An electron leaves."),
        (3.7, 5.6, "On its way, the electron frees about 200 others."),
        (5.9, 8.1, "They drift down together and light up the pixels."),
        (8.4, 11.6, "The faint end is where it started. That gives one angle."),
    )),
    "4_many_photons": (16.0, (
        (0.6, 4.6, "Every X-ray leaves its own track, with its own angle."),
        (5.2, 8.2, "One angle says little, so we stack them all."),
        (8.7, 12.4, "After 2,400 X-rays, a pattern appears."),
        (12.9, 15.5, "Its peaks point along the polarization."),
    )),
    "5_polarization_angle": (12.0, (
        (0.5, 5.4, "Turn the polarization, and the peaks turn with it."),
        (6.2, 11.5, "The peaks tell us the direction."),
    )),
    "6_polarization_degree": (14.0, (
        (0.3, 3.0, "When all X-rays swing the same way, the peaks are tall."),
        (3.6, 8.4, "When each swings its own way, the peaks fade."),
        (9.0, 13.6, "Their height tells us how polarized the light is."),
    )),
}
NAMES = tuple(SHOTS)
STILL_SECONDS = dict(zip(NAMES, (12.7, 8.9, 10.8, 14.6, 1.5, 4.4)))      # the moment drawn as a 4K figure
LOOPS = ("5_polarization_angle", "6_polarization_degree")          # last frame meets the first; the others fade
EVPA_DEG = 28.0                                                    # electric-vector angle, photon frame


def smooth(t, a, b):
    """0 before a, 1 after b, with zero speed and acceleration at both ends."""
    x = min(max((t - a) / (b - a), 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def energy_kev(t):
    """Photon energy in shot 2: 6 keV, then a geometric sweep to 50 keV."""
    return 6.0 * (50.0 / 6.0) ** smooth(t, 9.8, 13.4)


def degree(t):
    """Polarization degree in shot 6; the clip starts and ends fully polarized."""
    return 1.0 - smooth(t, 2.6, 6.2) + smooth(t, 8.2, 12.4)


def readout(name, t):
    """The one number shown on screen, if the shot has one."""
    if name == "2_emission_cloud" and t > 9.4:
        return f"{energy_kev(t):.0f} keV"
    if name == "6_polarization_degree":
        return f"{100 * degree(t):.0f}%"
    return ""
