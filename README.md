# X-ray polarimetry in six shots

Light swings as it travels, and in some places in the universe it prefers one
direction. For X-rays, that direction reveals magnetic fields and extreme
matter that ordinary images cannot show. These six short animations explain how a gas
detector measures it, one electron at a time.

From the second shot on, everything you see is drawn from simulated physics:
the electrons, the pixels and the final pattern come out of a calculation.

Created by **[Davide Fiorina](https://fiorotto8.github.io/)**
([ORCID 0000-0002-7104-257X](https://orcid.org/0000-0002-7104-257X)).

[![Tracks on the detector turn into a ring of angles with two peaks](animations/landscape/480p30/4_many_photons.webp)](animations/landscape/480p30/4_many_photons.mp4)

**Three colours, three meanings.** Pink is the electric field of the X-rays,
gold is electrons, and cyan is what the detector measures.

## The story

### 1. A polarized source

[![Electrons spiral around a neutron star's magnetic field and send out X-rays](animations/landscape/480p30/1_polarized_source.webp)](animations/landscape/480p30/1_polarized_source.mp4)

A spinning neutron star fills the space around it with fast electrons and a
magnetic field. The electrons spiral along the field and shine in X-rays. The
electric field of those X-rays swings across the magnetic field: they are
**polarized**.

[MP4](animations/landscape/480p30/1_polarized_source.mp4) ·
[Vertical](animations/vertical/480p30/1_polarized_source.mp4) ·
[4K figure](figures/1_polarized_source.png)

### 2. The emission cloud

[![Thousands of electrons leave an atom along the swing of the electric field](animations/landscape/480p30/2_emission_cloud.webp)](animations/landscape/480p30/2_emission_cloud.mp4)

When an atom absorbs an X-ray, it throws out an electron. Each electron picks
its own direction, but most leave along the swing of the electric field. Where
the cloud is dense, an electron is likely to go. At higher energies the cloud
leans forward, along the path of the X-ray.

[MP4](animations/landscape/480p30/2_emission_cloud.mp4) ·
[Vertical](animations/vertical/480p30/2_emission_cloud.mp4) ·
[4K figure](figures/2_emission_cloud.png)

### 3. One photon

[![One X-ray becomes a track of electrons, a set of lit pixels and one line](animations/landscape/480p30/3_one_photon.webp)](animations/landscape/480p30/3_one_photon.mp4)

In the detector gas, that electron frees about 200 others along less than half
a millimetre. They drift down together and light up the pixels. The track
starts faint and ends bright, so its faint end shows where it began, and in
which direction.

[MP4](animations/landscape/480p30/3_one_photon.mp4) ·
[Vertical](animations/vertical/480p30/3_one_photon.mp4) ·
[4K figure](figures/3_one_photon.png)

### 4. Many photons

One angle says little. The animation at the top of this page stacks 2,400 of
them around a ring, and two peaks appear: they point along the polarization.

[MP4](animations/landscape/480p30/4_many_photons.mp4) ·
[Vertical](animations/vertical/480p30/4_many_photons.mp4) ·
[4K figure](figures/4_many_photons.png)

### 5. The polarization angle

[![The two peaks turn together with the polarization](animations/landscape/480p30/5_polarization_angle.webp)](animations/landscape/480p30/5_polarization_angle.mp4)

Turn the polarization, and the peaks turn with it. Their position gives the
**direction**.

[MP4](animations/landscape/480p30/5_polarization_angle.mp4) ·
[Vertical](animations/vertical/480p30/5_polarization_angle.mp4) ·
[4K figure](figures/5_polarization_angle.png)

### 6. The polarization degree

[![The peaks fade as the X-rays lose their common direction](animations/landscape/480p30/6_polarization_degree.webp)](animations/landscape/480p30/6_polarization_degree.mp4)

When all X-rays swing the same way, the peaks are tall. When each swings its own
way, the ring is even. The height of the peaks gives the **degree** of
polarization.

[MP4](animations/landscape/480p30/6_polarization_degree.mp4) ·
[Vertical](animations/vertical/480p30/6_polarization_degree.mp4) ·
[4K figure](figures/6_polarization_degree.png)

Clips 5 and 6 loop without a jump; the others fade in and out. The vertical
clips carry no captions, so you can add your own.

## What is calculated, and what is simplified

**Calculated.** Every electron direction comes from the normalized Sauter
distribution for the oxygen K shell. Each 6 keV electron is then followed
collision by collision through dimethyl ether at 800 mbar, and its charge
drifts, spreads, is amplified and lands on 50 µm hexagonal pixels. The angle is
reconstructed from those pixels alone. The gas and readout values are those of
the [IXPE detectors](https://arxiv.org/abs/2107.05496).

For fully polarized 6 keV X-rays the simulated ring has a modulation of
0.59 ± 0.03, without any tuning. The IXPE detectors measured about 0.55 at
6.4 keV.

**Simplified.**

- Shot 1 is an artist's view of a pulsar wind nebula and is not to scale.
- Shot 2 follows only X-rays absorbed by the oxygen K shell. Above about 30 keV,
  most X-rays in oxygen scatter instead.
- Shot 3 shows an event chosen because it is easy to read. The 2,400 photons of
  shots 4 to 6 are not selected in any way.
- The amplification stage is included in the numbers but not drawn, and all
  motion is slowed down.

[The rendering guide](docs/rendering.md) gives the details of the simulation.
[CrossSectionDescription.md](CrossSectionDescription.md) is the full physics
reference, with equations, conventions, limits and literature.

## Files

| Folder | Contents |
|---|---|
| `figures/` | six 3840×2160 PNG figures |
| `animations/landscape/480p30/` | six MP4s (854×480, 30 fps) and small animated WebPs, with captions |
| `animations/vertical/480p30/` | the same six shots framed for phones (480×854) |

The 1080p60 masters are rendered locally and are not stored in Git.

The first visual set, with its 12 animations, 11 figures and PyVista renderer,
is kept complete on the
[`old-animation` branch](https://github.com/fiorotto8/XPol_art/tree/old-animation).

## Install, test and render

Use Python 3.11 or newer from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --editable ".[test]"
python -m pytest
```

Rendering also needs FFmpeg and [Blender](https://www.blender.org/) 5.3:

```bash
python scripts/render_all.py --blender /path/to/blender --only 3_one_photon   # half-size draft
```

See [the rendering guide](docs/rendering.md) for the full production run.

```text
src/xpol_art/       validated physics: angular distribution, frames, sampling
visualization/      story.py (captions), events.py (simulation), shots.py and stage.py (Blender)
scripts/            render, preview, manifest and release tools
tests/              physics, simulation and release tests
docs/               rendering guide
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and
[RELEASING.md](RELEASING.md) for the release checklist.

Code is MIT licensed, except `visualization/stage.py` (BSD-3-Clause).
Documentation and media are CC BY 4.0. The exact scopes and a suggested
attribution are in [LICENSES/README.md](LICENSES/README.md); citation metadata is
in [CITATION.cff](CITATION.cff).
