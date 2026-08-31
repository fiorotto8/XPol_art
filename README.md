# Photoelectric X-ray polarimetry — visual workflow

This repository renders a cohesive scientific-art set that connects the
microscopic photoelectric differential cross section to a statistical
polarization measurement. The visible work is made in headless PyVista/VTK,
finished with a restrained cinematic compositor, and encoded to H.264 MP4 with
FFmpeg. It is intentionally not a collection of conventional analysis plots.

Created by **[Davide Fiorina](https://fiorotto8.github.io/)**
([ORCID 0000-0002-7104-257X](https://orcid.org/0000-0002-7104-257X)).

[CrossSectionDescription.md](CrossSectionDescription.md) is the physics source
of truth. The numerical physics lives under `src/xpol_art/`; rendering code
under `visualization/` never reimplements the angular cross section.

[![Astronomical polarized X-rays entering a gas detector and becoming a reconstructed modulation curve](docs/assets/hero_preview.jpg)](figures/hero.png)

The visual convention is consistent throughout: photons enter from the top,
the gas interaction volume occupies the middle, and the readout plane is at the
bottom. Individual photoelectrons are stochastic. Polarization appears only
after many reconstructed directions accumulate into an azimuthal modulation.

## Gallery

| Direction-space view | Statistical measurement |
|---|---|
| [![Polarized Sauter direction globe](docs/assets/direction_globe_preview.jpg)](figures/direction_globe_polarized.png) | [![Tracks progressively filling the azimuthal modulation](docs/assets/tracks_to_modulation_preview.jpg)](figures/tracks_to_modulation.png) |
| Fixed-radius direction globe: brightness reveals the favored emission directions. | True sampled tracks become reconstructed angles, then a modulation curve. |

The [probability-volume animation](animations/energy_evolution.mp4) and the
[fixed-radius direction-globe animation](animations/energy_evolution_direction_globe.mp4)
provide complementary 3-D readings of the same polarized Sauter distribution.
Matching [unpolarized volume](animations/energy_evolution_unpolarized.mp4) and
[unpolarized globe](animations/energy_evolution_direction_globe_unpolarized.mp4)
animations use the same energy and camera evolution without assigning an EVPA.

## Quick start from a source checkout

Requirements are Python 3.11 or newer, `ffmpeg` and `ffprobe` on `PATH`, an
FFmpeg build with the `libx264` encoder, and a VTK installation with a working
off-screen backend. On Ubuntu or WSL, the native packages used by continuous
integration are:

```bash
sudo apt-get update
sudo apt-get install --yes --no-install-recommends \
  ffmpeg fonts-dejavu-core libegl1 libgl1-mesa-dri xauth xvfb
```

Create an isolated environment in the repository and install the project in
editable mode:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --editable ".[test]"
python -m pytest
```

For rendering without the test tools, install `--editable ".[render]"` instead.
The default wheel keeps the reusable physics package lightweight and requires
only NumPy; renderer dependencies are opt-in.

Start with one draft render before launching the complete production set:

```bash
python scripts/render_all.py --quality draft --only hero
```

The editable install exposes the reusable `xpol_art` physics package. The
finished scene definitions and render orchestrator intentionally remain
checkout-resident under `visualization/` and `scripts/`; rendering the artwork
therefore requires the source tree rather than only an installed wheel. The
source distribution contains the complete media set and can also serve as a
self-contained checkout.

### Headless rendering

The renderer sets `PYVISTA_OFF_SCREEN=true` and selects the tested EGL path by
default, avoiding an ambient WSLg `DISPLAY` during long production sequences.
If EGL is unavailable but an X server or Xvfb is available, retain `DISPLAY`
explicitly:

```bash
xvfb-run --auto-servernum env XPOL_ART_USE_DISPLAY=1 \
  python scripts/render_all.py --quality draft --only hero
```

## Delivered set

All eleven production stills are 3840×2160 PNGs.

| Still | What it communicates |
|---|---|
| [2 keV DCS sculpture](figures/cross_section_02kev.png) | Low-beta, nearly dipolar oxygen-K probability volume |
| [10 keV DCS sculpture](figures/cross_section_10kev.png) | Intermediate-energy 3-D probability volume |
| [80 keV DCS sculpture](figures/cross_section_80kev.png) | Relativistically forward-focused probability volume |
| [Polarized direction globe](figures/direction_globe_polarized.png) | Fixed-radius directional field with EVPA-aligned bright sectors |
| [Unpolarized direction globe](figures/direction_globe_unpolarized.png) | Azimuthally uniform fixed-radius directional field |
| [Photoelectric interaction](figures/photoelectric_interaction.png) | Photon absorption, interaction vertex, and sampled photoelectron |
| [Gas-cell polarimeter](figures/gas_cell_polarimeter.png) | Transparent detector, electron tracks, reconstruction, and bottom readout |
| [Tracks to modulation](figures/tracks_to_modulation.png) | Statistical accumulation and detector angular-response comparison |
| [Polarization angle through phase](figures/polarization_angle_phase.png) | Modulation phase as the EVPA observable |
| [Polarization degree through amplitude](figures/polarization_degree_amplitude.png) | Modulation amplitude as the polarization-degree observable |
| [Hero illustration](figures/hero.png) | Astronomical source → gas detector → tracks → modulation → polarization |

The ten cinematic production animations are 1920×1080 at 24 fps, encoded as
H.264 `yuv420p` with CRF 17 and web fast-start. Each canonical MP4 has a
same-stem GIF preview derived from that final master at 960×540 and
approximately 12 fps with an infinite loop.

| Animation | Preview | Duration | What it communicates |
|---|---|---:|---|
| [Polarized energy evolution](animations/energy_evolution.mp4) | [GIF](animations/energy_evolution.gif) | 9.0 s | Cue-free orbit around the probability-volume lobes, marked EVPA, and true readout-plane azimuth marginal |
| [Unpolarized energy evolution](animations/energy_evolution_unpolarized.mp4) | [GIF](animations/energy_evolution_unpolarized.gif) | 9.0 s | Matching energy evolution with uniform azimuth and no assigned EVPA |
| [Polarized direction globe](animations/energy_evolution_direction_globe.mp4) | [GIF](animations/energy_evolution_direction_globe.gif) | 9.0 s | Fixed-radius view whose two bright sectors identify favored directions |
| [Unpolarized direction globe](animations/energy_evolution_direction_globe_unpolarized.mp4) | [GIF](animations/energy_evolution_direction_globe_unpolarized.gif) | 9.0 s | Matching fixed-radius view with an azimuthally uniform bright band |
| [Photoelectric interactions](animations/photoelectric_interactions.mp4) | [GIF](animations/photoelectric_interactions.gif) | 6.5 s | Entering photons, absorption vertices, and sampled electron tracks |
| [Photoelectron emission](animations/photoelectron_emission.mp4) | [GIF](animations/photoelectron_emission.gif) | 6.5 s | Compatibility release name for the same deterministic interaction sequence and tracked renderer |
| [Gas-cell orbit](animations/gas_cell_orbit.mp4) | [GIF](animations/gas_cell_orbit.gif) | 5.0 s | Spatial orbit around the transparent polarimeter and readout geometry |
| [Tracks to modulation](animations/tracks_to_modulation_animation.mp4) | [GIF](animations/tracks_to_modulation_animation.gif) | 12.0 s | Slow accumulation, ideal-versus-blurred response, and a three-second final hold |
| [Polarization angle](animations/polarization_angle_animation.mp4) | [GIF](animations/polarization_angle_animation.gif) | 5.5 s | EVPA rotation expressed through modulation phase |
| [Polarization degree](animations/polarization_degree_animation.mp4) | [GIF](animations/polarization_degree_animation.gif) | 5.5 s | Polarization fraction expressed through modulation amplitude |

Three complementary statistical animations use the same 1920×1080, 24 fps,
H.264 `yuv420p` delivery contract and cinematic palette. They revisit angle,
degree, and event accumulation from a clean top-down readout-plane view rather
than duplicating the 3-D scenes.

`photoelectric_interactions.mp4` and `photoelectron_emission.mp4` intentionally
share one physics and scene implementation. The latter preserves the older
public filename; both are rendered from the canonical `xpol_art` Sauter model
with the same fixed event seed.

| Companion animation | Preview | Duration | What it communicates |
|---|---|---:|---|
| [Track accumulation](animations/tracks_accumulation.mp4) | [GIF](animations/tracks_accumulation.gif) | 22.0 s | Individual reconstructed photoelectron azimuths progressively fill the histogram and reveal the finite-sample modulation estimator |
| [Polarization degree](animations/polarization_degree.mp4) | [GIF](animations/polarization_degree.gif) | 12.8 s | The direction population changes modulation amplitude at fixed EVPA |
| [Polarization angle](animations/polarization_angle.mp4) | [GIF](animations/polarization_angle.gif) | 8.0 s | The readout-plane EVPA rotates together with the two-fold modulation phase |

The native companion renderer isolates intrinsic Sauter statistics, uses the
canonical oxygen K-shell binding energy, and keeps event identity fixed during
degree and angle motion. Track accumulation uses true initial directions with
no detector blur; it is separate from the declared detector `mu100` response
used elsewhere.
For the explicit comparison between a nearly fully modulated ideal beam and
the response-equivalent flat pedestal introduced by limited angular
resolution, use the cinematic
[tracks-to-modulation animation](animations/tracks_to_modulation_animation.mp4).

The readout-plane glow in the four energy animations is the microscopic
azimuth marginal `integral W d(cos theta)`, before detector transport or
angular-resolution smearing. The volume and globe versions are complementary:
volume encodes probability through shape (`r^3 proportional to W`), while the
globe makes the directional meaning explicit by holding radius fixed. Neither
view represents the energy-dependent total photoelectric interaction rate.

## Physics contract

- The validated angular physics always uses a **photon-local frame**:
  `k_local = +z`, `e1_local = +x`, and
  `e2_local = k_local × e1_local = +y`. An EVPA of zero is along `+e1`.
- The artwork uses a separate **visible laboratory frame** so the detector reads
  naturally from top to bottom: `k_lab = -z`, `e1_lab = +x`, and
  `e2_lab = k_lab × e1_lab = -y`. The entrance window is at the top
  (`+z`) and the readout plane is at the bottom (`-z`). The photon-local
  samples are rotated into this right-handed lab frame; the cross section is
  not redefined for the camera.
- Photoelectric maxima are parallel to the EVPA.
- The artwork uses the normalized leading-order Sauter K-shell kernel.
- Electron speed is computed from `T_e = E_gamma - B_K`, with an oxygen K-shell
  binding energy of 0.5431 keV for this first visual set.
- The DCS sculpture is a probability volume: `r^3` is proportional to the
  normalized `W = (1/sigma) d sigma/dOmega`. Thus each solid-angle wedge has
  volume proportional to its probability. A common reference density is used
  across the energy sequence.
- The alternate direction globe keeps every direction at the same radius and
  maps `W(theta, phi)` to surface brightness and color. Its scalar field is
  divided by the peak in each frame for legibility, so it communicates angular
  shape, not an absolute rate or a cross-energy change in normalization. The
  underlying Sauter density remains normalized over solid angle.
- Equal-weight electron rays and particles are sampled from the same Sauter
  distribution; they are not placed by hand.
- Microscopic initial directions, stylized gas transport, and reconstructed
  detector azimuths are separate layers. The reconstructed examples use a
  declared illustrative `mu100`, never as a replacement for the Sauter kernel.
- Where a visible track is paired event-by-event with a reconstructed angle,
  an explicit Gaussian angular-resolution response uses
  `exp(-2 sigma_phi^2) = mu100 / Abar_Sauter`. Track tangents remain true
  Sauter samples; only their reconstructed azimuths are smeared.
- No absolute photoelectric rate is implied. In particular, the forbidden
  `Z^5 E^-7/2` estimate is not used as a production cross section.

Energy and polarization affect different statistical coordinates of the same
3-D distribution. Photon energy changes electron speed and therefore the
**probability distribution of polar angle** `theta`, including relativistic
forward focusing; it does not assign one deterministic `theta` to an energy.
Linear-polarization angle sets the phase of the two-fold **azimuthal** `phi`
distribution, while polarization degree sets its amplitude. Individual
photoelectrons remain stochastic samples, so polarization emerges only after
many reconstructed azimuths fill the modulation histogram.

For this idealized K-shell kernel, a 100% linearly polarized beam measured with
perfect angular resolution has a fully modulated azimuthal law proportional to
`1 + cos(2(phi - psi))`. Finite detector angular resolution attenuates the
second harmonic, fills the ideal minima, and produces a response-equivalent
flat pedestal. That pedestal is a useful visual decomposition of the detector
response; it is not a claim that some photons became intrinsically
unpolarized. For an unpolarized beam, `phi` is uniform and EVPA `psi` is
undefined (not zero).

The 2.0 keV oxygen-K artwork has `T_e = 1.4569 keV` and `beta ≈ 0.075`.
It is included to show the smooth dipole-limit behavior, but lies below the
source document's quoted `beta > 0.1` formal Sauter domain and is therefore a
clearly identified low-beta illustrative extrapolation, not a precision atomic
prediction near threshold.

The gas tracks are scientific illustration seeded tangent to true sampled
directions, not a Geant4/Garfield detector-transport claim.

## Reproduce and verify

Render the eleven stills and nine cinematic animations at the delivered
settings, then render the three top-down companion animations with their
dedicated workflow:

```bash
python scripts/render_all.py --quality production
python scripts/render_companion_animations.py --quality production
```

Render one or several selected items during iteration by repeating `--only`:

```bash
python scripts/render_all.py --quality draft \
  --only gas_cell_polarimeter \
  --only tracks_to_modulation

python scripts/render_companion_animations.py --quality draft \
  --only tracks_accumulation
```

The cinematic `tracks_to_modulation_animation` progresses slowly from one
event to 2,000 reconstructed tracks, then holds its final state for three
seconds. Its displayed pedestal is the equivalent flat contribution produced
by limited angular resolution, not an added unpolarized source component.
Both renderers stream frames to FFmpeg rather than storing them in the project
directory; a sibling `.part.mp4` is promoted atomically only after the encode
succeeds.

Regenerate every GIF preview from the final MP4 masters with one deterministic
FFmpeg palette-generation/palette-use profile:

```bash
python scripts/generate_gif_previews.py
```

The preview generator uses restrained ordered dithering and validates full
decoding, dimensions, timing, and infinite looping before atomically promoting
each `.part.gif`.

Rebuild the checksummed output manifest without rendering:

```bash
python scripts/render_all.py --manifest-only
```

Verify the complete release inventory, PNG properties, MP4 metadata, readable
same-stem GIFs, SHA-256 checksums, and an end-to-end decode of every MP4:

```bash
python scripts/verify_release.py --decode-videos
```

Scene sampling is seeded and the committed manifest identifies the exact
delivered files. The three companion masters were copied without altering the
source files; their destination-native renderer incorporates the canonical
oxygen binding energy, temporally coherent fixed variates, an undefined EVPA
at zero polarization, and an estimator-derived accumulation arrow for
subsequent renders. The checksums prove that a local artifact matches this
release; they
do not promise byte-identical rerenders across different VTK/Matplotlib
renderers, GPU drivers, installed fonts, library versions, or FFmpeg builds.
Use the manifested masters as the reference release set.

## AI-assisted production

This release used two complementary AI-assisted workflows with deliberately
separate roles.

| Role | Tool and model |
|---|---|
| Prompt development and documentation | OpenAI GPT-5.6-sol, High reasoning effort |
| Local repository execution, code work, testing, and rendering | Claude Code 2.1.245 routed to the self-hosted Qwen model `qwen3.8:27b-mtp-bf16` |

The local Claude Code profile used LiteLLM as an API-compatibility layer in
front of Ollama. Its Claude-style model name was a routing alias; inference was
performed by the Qwen model rather than a hosted Anthropic model. The configured
model reports 27.3 billion parameters, BF16 weights, a 262,144-token context,
completion/vision/tool/thinking capabilities, and four-token MTP draft
prediction.

The local execution configuration recorded on 2026-08-25 was:

- one NVIDIA RTX PRO 6000 Blackwell Workstation Edition GPU, with 97,887 MiB
  VRAM reported by NVIDIA-SMI and driver 610.57.04;
- an Intel Core Ultra 7 265 CPU with 20 cores and 20 logical processors;
- approximately 64 GB of system memory; and
- Ubuntu 24.04 with kernel 6.17.0-1030-oem and Ollama 0.32.15.

These systems were production tools, not scientific authorities or credited
authors. [CrossSectionDescription.md](CrossSectionDescription.md), the validated
physics implementation, its tests, and the checksummed artifacts define the
scientific record. Prompts, chat transcripts, credentials, private endpoints,
and machine-local agent instructions such as `CLAUDE.md` are intentionally not
distributed with the repository.

## Repository layout

```text
src/xpol_art/             validated density, sampling, and frame rotations
tests/                    normalization, moments, conventions, and samplers
visualization/            renderer and finished scene definitions
scripts/render_all.py     still/animation orchestration and manifest writer
scripts/render_companion_animations.py  top-down statistical animation renderer
scripts/verify_release.py independent release-artifact verifier
figures/                  eleven 4K still deliverables
animations/               twelve 1080p MP4 masters
render_manifest.json      assumptions, output inventory, SHA-256 checksums
```

## Contributing and releases

See [CONTRIBUTING.md](CONTRIBUTING.md) for the physics, rendering, testing, and
pull-request contract. Maintainers should follow [RELEASING.md](RELEASING.md)
and record user-visible changes in [CHANGELOG.md](CHANGELOG.md).

## Citation and licensing

GitHub and compatible reference managers can read the complete software
citation from [CITATION.cff](CITATION.cff). Please cite the exact release used
and retain the author, ORCID, version, and release URL where available.

The repository uses scoped licensing:

- source code, tests, rendering workflows, and software-support files are
  available under the [MIT License](LICENSE);
- documentation, preview images, 4K figures, and MP4 animations are available
  under [Creative Commons Attribution 4.0 International](LICENSES/CC-BY-4.0.txt).

The precise file scopes and a suggested media attribution are documented in
[LICENSES/README.md](LICENSES/README.md).
