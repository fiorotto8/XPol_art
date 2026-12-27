# Rendering guide

Run every command from the repository root.

## What you need

- Python 3.11 or newer with this package: `python -m pip install --editable ".[render]"`
- [Blender](https://www.blender.org/) 5.3 with a GPU that EEVEE supports
- FFmpeg and `ffprobe` on `PATH`, with `libx264` and the `drawtext` filter

Captions use the Inter font that ships with Blender, so no font has to be
installed. Give the Blender executable with `--blender` or in the `BLENDER`
variable.

## Drafts

```bash
python scripts/render_all.py --only 3_one_photon                      # landscape
python scripts/render_all.py --only 3_one_photon --format vertical
```

Drafts are half size at 30 fps and go to the ignored folder `frames/draft/`. They
never replace finished files.

To look at single moments, call the shots file directly. This draws seconds 2.9
and 6.6 of shot 3 at 960×540, with 24 samples:

```bash
python -m visualization.events frames/events.npz                      # once: simulate the events
"$BLENDER" -b --factory-startup -P visualization/shots.py -- \
  3_one_photon frames/events.npz frames/look 960 540 30 24 0 1  2.9 6.6
```

## Production

```bash
python scripts/render_all.py --quality production --format landscape  # 1080p60 masters
python scripts/render_all.py --quality production --format vertical
python scripts/render_all.py --stills                                 # 4K figures
python scripts/export_previews.py --format landscape                  # tracked MP4s and WebPs
python scripts/export_previews.py --format vertical
python scripts/export_manifest.py                                     # render_manifest.json
python scripts/verify_release.py --decode-videos --masters
```

The two master runs draw 9,960 frames, about an hour on an NVIDIA GB10. Use
`--workers` to set how many Blender processes run at a time, `--only` to rebuild
some of the shots, and `--resume` to continue an interrupted run when no code has
changed.

| Tier | Landscape | Vertical | Where |
|---|---|---|---|
| 480p30 MP4 | 854×480 | 480×854 | Git and source distribution |
| 20 fps WebP | 640×360 | 360×640 | Git and source distribution |
| 1080p60 MP4 | 1920×1080 | 1080×1920 | local, ignored by Git |

Every file is written under a temporary name, checked, and then renamed. The
verifier checks sizes, rates, frame counts, credit metadata, checksums and the
list of files, and `--decode-videos` decodes every MP4. A fresh clone can run it
without masters. Masters of the first set may stay in the same `1080p60/` folders;
the names do not collide.

## How it works

| File | Role |
|---|---|
| `visualization/story.py` | length, captions and on-screen numbers of each shot |
| `visualization/events.py` | the simulation; writes everything the shots draw to one file |
| `visualization/shots.py` | the six shots, as plain functions of time |
| `visualization/stage.py` | small Blender toolkit: scene, materials, points, lines |

Because a frame depends only on its time, any frame can be drawn alone and
several Blender processes can share one clip.

## The simulation

1. **Emission.** Directions come from the validated Sauter sampler in
   `src/xpol_art/`, for 6 keV photons and the oxygen K shell. Rendering code must
   not derive the cross section again. In dimethyl ether (DME) carbon absorbs a
   share of the photons too; its K-shell electrons follow almost the same
   distribution and are not simulated separately.
2. **Transport.** Joy's single-scattering Monte Carlo: screened Rutherford elastic
   scattering and Joy–Luo energy loss in DME at 800 mbar. One electron is freed
   for every 28 eV deposited, plus a 0.5 keV Auger electron.
3. **Readout.** The charge drifts down a 10 mm gap with 68 µm/√cm transverse
   diffusion, is multiplied with exponential fluctuations, and is collected by
   hexagonal pixels with a 50 µm pitch.
4. **Reconstruction.** A two-pass moments analysis finds the axis of the track,
   then its faint end, then the direction near that end.

Pressure, gap, pitch, diffusion and energy per electron are taken from Tables 1
and 2 of the [IXPE detector paper](https://arxiv.org/abs/2107.05496).
`python -m visualization.events` checks energy conservation, the brighter end of
the tracks and the recovered polarization angle.

## Reading the pictures

- **Emission cloud:** the surface follows `r³ ∝ W`, the normalized density, and the
  sampled electrons fill it evenly. Dense therefore means likely, at every energy.
  The same random numbers are used at all energies, so each dot keeps its identity.
- **Pixels:** brightness is proportional to the collected charge.
- **Ring:** height is the number of photons per 5° bin. A line has no arrow, so in
  shot 4 each angle is placed on one of its two sides at random, and in shots 5
  and 6 half on each. There, each angle is also shared between its two nearest bins
  so the bars move smoothly. The pale curve is the expected pattern for the
  simulated detector.
- **Shots 5 and 6** reuse the reconstructed angles of shot 4, turned with the
  polarization; the detector is taken to respond equally in all directions.
- **Polarization degree:** at a degree of 40%, 40% of the photons swing along the
  common direction and 60% each have their own random one.
- **Energy sweep:** it shows the shape of the emission, not how often it happens.

## Production provenance of the first set

This section describes the first visual set, now on the
[`old-animation` branch](https://github.com/fiorotto8/XPol_art/tree/old-animation).

The 1.0.0 visual set used OpenAI GPT-5.6-sol for prompt development and
documentation, and Claude Code 2.1.245 routed through LiteLLM/Ollama to the
self-hosted `qwen3.8:27b-mtp-bf16` model for local execution, code, tests, and
rendering. The recorded workstation used an NVIDIA RTX PRO 6000 Blackwell
Workstation Edition GPU, an Intel Core Ultra 7 265 CPU, approximately 64 GB of
memory, Ubuntu 24.04, and Ollama 0.32.15.

Those systems are production tools, not scientific authorities or credited
authors. The source document, validated implementation, tests, and checksummed
artifacts define the scientific record. Prompts, chat transcripts, credentials,
private endpoints, and machine-local agent instructions are intentionally not
distributed.

The portrait adaptation and 60 fps exports were implemented and rendered in Codex. Their watermark
retains the requested attribution text; the historical local-Qwen workflow above
refers to the original landscape production.
