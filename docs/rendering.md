# Rendering guide

This guide covers iterative rendering, production output, headless VTK setup,
GIF generation, and release verification. Run every command from the repository
root after installing the `render` or `test` optional dependencies.

## Native requirements

Rendering needs `ffmpeg` and `ffprobe` on `PATH`, an FFmpeg build with
`libx264` and the `drawtext` filter, DejaVu Sans fonts, and a working
PyVista/VTK off-screen backend. The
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

## Production and preview exports

Both orientations have separate output tiers:

| Tier | Landscape | Vertical | Distribution |
|---|---|---|---|
| 480p30 MP4 + GIF | 854×480 | 480×854 | Git and source distribution |
| 1080p60 MP4 only | 1920×1080 | 1080×1920 | Local, ignored by Git |

The production renderers evaluate the scenes at 60 fps. `export_previews.py`
derives 30 fps MP4s by frame selection and downscaling, then creates same-stem
GIFs. GIF stores delays in hundredths of a second, so 30/40 ms frame delays
provide an average of 30 fps. No interpolated optical-flow frames are used.

```bash
python3 scripts/render_all.py --quality production --no-manifest
python3 scripts/render_companion_animations.py --quality production
python3 scripts/render_all.py --format vertical --quality production --no-manifest
python3 scripts/render_companion_animations.py --format vertical --quality production
python3 scripts/export_previews.py --format landscape
python3 scripts/export_previews.py --format vertical
python3 scripts/render_all.py --manifest-only
python3 scripts/verify_release.py --decode-videos --masters
```

The first command also regenerates the eleven stills. To render only specific
animations, repeat `--only <stem>`; both renderers and the export tool accept
this selector. The separate GIF tool can regenerate GIFs from existing 480p30
MP4s, without requiring local high-resolution masters:

```bash
python3 scripts/generate_gif_previews.py --format landscape
python3 scripts/generate_gif_previews.py --format vertical
```

Paths are `animations/<orientation>/480p30/` and
`animations/<orientation>/1080p60/`. Native masters have a local manifest in
their ignored directory; `render_manifest.json` covers only the 11 stills and
48 distributable animation files. Fresh clones can run the default release
verifier without downloading or rendering masters. `--masters` additionally
checks local high-resolution files.

The verifier checks fixed dimensions, frame counts, rates, codecs, duration,
watermark metadata, checksums and inventory; `--decode-videos` decodes every
MP4 fully. Pillow fully decodes GIFs and checks their looping and timing.
Tracked high-resolution animation files are rejected. Source packaging excludes
the local master directories even when they exist in the checkout.

All video renders receive `By Davide Fiorina via Local Qwen3.8` through the
shared encoder. At 1080p, landscape credits are 24 px in the top-right corner;
portrait credits are 16 px at 74% of frame height. Previews inherit the scaled
credit. Portrait scenes contain no titles, captions, equations or chart labels.

Completed outputs are validated before atomic promotion. GIF palettes live in
temporary directories. Checksums identify the shipped artifacts; GPU, fonts,
VTK, Pillow and FFmpeg versions can produce small differences on rerender.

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

The portrait adaptation and 60 fps exports were implemented and rendered in Codex. Their watermark
retains the requested attribution text; the historical local-Qwen workflow above
refers to the original landscape production.
