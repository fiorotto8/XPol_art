# Rendering guide

This guide covers iterative rendering, production output, headless VTK setup,
GIF generation, and release verification. Run every command from the repository
root after installing the `render` or `test` optional dependencies.

## Native requirements

Rendering needs `ffmpeg` and `ffprobe` on `PATH`, an FFmpeg build with
`libx264`, suitable fonts, and a working PyVista/VTK off-screen backend. The
Ubuntu and WSL packages used in continuous integration are:

```bash
sudo apt-get update
sudo apt-get install --yes --no-install-recommends \
  ffmpeg fonts-dejavu-core libegl1 libgl1-mesa-dri xauth xvfb
```

Confirm video encoding support before a production run:

```bash
ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264
ffprobe -hide_banner -version
```

The cinematic renderer sets `PYVISTA_OFF_SCREEN=true` and prefers EGL. To use
an available X server or Xvfb instead, opt in explicitly:

```bash
xvfb-run --auto-servernum env XPOL_ART_USE_DISPLAY=1 \
  python scripts/render_all.py --quality draft --only hero
```

## Iterative renders

`draft` output never replaces canonical media. Without `--output-dir`, both
renderers write under `frames/draft/`, which is intentionally ignored:

```bash
python scripts/render_all.py --quality draft \
  --only gas_cell_polarimeter \
  --only tracks_to_modulation

python scripts/render_companion_animations.py --quality draft \
  --only tracks_accumulation
```

Choose an explicit destination when useful:

```bash
python scripts/render_all.py --quality draft --only hero \
  --output-dir /tmp/xpol-art-preview

python scripts/render_companion_animations.py --quality draft --smoke \
  --only polarization_degree \
  --output-dir /tmp/xpol-companion-smoke
```

Companion smoke renders contain four frames and add an `_smoke` suffix.
Interrupted animation encodes use sibling `.part.mp4` files and never replace
a completed output.

## Production masters

The production contract is:

- eleven 3840×2160 RGB PNG figures;
- twelve 1920×1080 H.264 `yuv420p` MP4 animations at 24 fps; and
- twelve same-stem GIF previews at 960×540 and approximately 12 fps with
  infinite looping.

Render the nine cinematic animations and all stills, then the three statistical
companions:

```bash
python scripts/render_all.py --quality production
python scripts/render_companion_animations.py --quality production
```

Production output without `--output-dir` is the only render mode that writes
to `figures/` or `animations/`. The cinematic command regenerates the
manifest after its selected production outputs; when companion masters or GIFs
also change, regenerate it again after the entire artifact set is final.

## GIF previews and manifest

GIFs are always derived from the same-stem final MP4 rather than independently
rendered:

```bash
python scripts/generate_gif_previews.py
```

The generator uses a per-video palette, restrained ordered dithering, full
Pillow decoding, duration checks, and atomic `.part.gif` promotion. Temporary
palettes live outside the repository.

Regenerate the checksummed manifest only after all canonical masters and
previews are final:

```bash
python scripts/render_all.py --manifest-only
```

Then verify inventory, checksums, exact production dimensions and codecs, PNG
mode, GIF timing/looping, and a full MP4 decode:

```bash
python scripts/verify_release.py --decode-videos
```

Checksums identify the shipped masters. VTK, GPU, fonts, Pillow, Matplotlib, and
FFmpeg versions can produce small byte or pixel differences across valid
rerenders, so review every changed artifact before committing it.

## Scientific rendering boundaries

All scenes consume the validated public APIs in `src/xpol_art/`; rendering
code must not rederive the cross section. The four energy views show normalized
angular shape, not an energy-dependent absolute rate. Probability-volume scenes
use `r³ ∝ W`, while direction globes hold radius fixed and encode their
frame-normalized density through color and brightness.

True Sauter directions, stylized tracks, and reconstructed detector azimuths
are distinct. Where the cinematic track view uses a declared `mu100`, Gaussian
angular resolution attenuates the true second harmonic; its flat pedestal is a
response decomposition, not an intrinsically unpolarized photon population.
See [the physics source of truth](../CrossSectionDescription.md) for the full
equations and validity limits.

## Production provenance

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
