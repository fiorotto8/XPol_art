# X-ray polarimetry in six shots

Light swings as it travels, and in some places in the universe it prefers one
direction. For X-rays, that direction reveals magnetic fields and extreme matter
that ordinary images cannot show. Six short animations explain how a gas detector
measures it, one electron at a time.

<table>
<tr>
<td width="50%" valign="top">

[![Electrons spiral around a neutron star's magnetic field and send out X-rays](animations/landscape/480p30/1_polarized_source.webp)](animations/landscape/480p30/1_polarized_source.mp4)<br>**1. A polarized source.** Electrons spiral in a magnetic field and shine in X-rays. Their electric field swings across the magnetic field.

</td>
<td width="50%" valign="top">

[![Thousands of electrons leave an atom along the swing of the electric field](animations/landscape/480p30/2_emission_cloud.webp)](animations/landscape/480p30/2_emission_cloud.mp4)<br>**2. The emission cloud.** An atom absorbs an X-ray and throws out an electron, most likely along that swing.

</td>
</tr>
<tr>
<td width="50%" valign="top">

[![One X-ray becomes a track of electrons, a set of lit pixels and one line](animations/landscape/480p30/3_one_photon.webp)](animations/landscape/480p30/3_one_photon.mp4)<br>**3. One photon.** The electron frees about 200 others, and they light up the pixels. The faint end of the track is where it began.

</td>
<td width="50%" valign="top">

[![Tracks on the detector turn into a ring of angles with two peaks](animations/landscape/480p30/4_many_photons.webp)](animations/landscape/480p30/4_many_photons.mp4)<br>**4. Many photons.** Stack 2,400 angles around a ring, and two peaks appear along the polarization.

</td>
</tr>
<tr>
<td width="50%" valign="top">

[![The two peaks turn together with the polarization](animations/landscape/480p30/5_polarization_angle.webp)](animations/landscape/480p30/5_polarization_angle.mp4)<br>**5. The polarization angle.** The position of the peaks gives the direction.

</td>
<td width="50%" valign="top">

[![The peaks fade as the X-rays lose their common direction](animations/landscape/480p30/6_polarization_degree.webp)](animations/landscape/480p30/6_polarization_degree.mp4)<br>**6. The polarization degree.** The height of the peaks shows how many X-rays share that direction.

</td>
</tr>
</table>

Pink is the electric field of the X-rays, gold is electrons, and cyan is what the
detector measures.

**Download:** [landscape clips with captions](animations/landscape/480p30) ·
[vertical clips without captions](animations/vertical/480p30) ·
[4K figures](figures)

## What is real

From shot 2 on, everything is drawn from a simulation. Electrons start with the
Sauter distribution, are followed collision by collision through the gas, and the
angle is reconstructed from the pixels alone. Gas and readout values are those of
the [IXPE detectors](https://arxiv.org/abs/2107.05496). For fully polarized 6 keV
X-rays the simulated modulation is 0.59 ± 0.03; IXPE measured about 0.55 at 6.4 keV.

What is simplified: shot 1 is an artist's view, not to scale. Shot 2 shows only
absorption by the oxygen K shell; above about 30 keV most X-rays in oxygen scatter
instead. Shot 3 is an event chosen because it is easy to read, while the photons
of shots 4 to 6 are not selected. The amplification stage is not drawn, and all
motion is slowed down. [The physics in full](CrossSectionDescription.md).

## Render it yourself

You need Python 3.11, FFmpeg and [Blender](https://www.blender.org/) 5.3.

```bash
pip install numpy pytest
python -m pytest
python render.py --blender /path/to/blender
```

This draws quick drafts. `python render.py --help` lists the full-quality options.

## Reuse

Created by [Davide Fiorina](https://fiorotto8.github.io/)
([ORCID](https://orcid.org/0000-0002-7104-257X)). Animations, figures and texts are
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use them freely and keep
the credit. The code is [MIT](LICENSE), except `visualization/stage.py` (BSD-3-Clause).
The first version of the animations is on the
[`old-animation` branch](https://github.com/fiorotto8/XPol_art/tree/old-animation).
