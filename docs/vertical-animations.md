# Portrait animations

The 12 portrait animations contain only animated geometry and the small credit
**By Davide Fiorina via Local Qwen3.8**. Titles, captions, numerical readouts,
legend text and chart labels are absent.

## Output tiers

- `animations/vertical/480p30/`: tracked 480×854 MP4s and same-stem GIFs at
  30 fps. GIF delays alternate between 30 and 40 ms to average 30 fps.
- `animations/vertical/1080p60/`: local native 1080×1920 MP4 masters at 60 fps,
  with their own ignored manifest. No high-resolution GIFs are produced.

Landscape uses the same structure, with 854×480 previews and 1920×1080 masters.
The root `render_manifest.json` inventories both preview collections and the
11 still figures. High-resolution masters are excluded from Git and packaging.

## Render and verify

```bash
python3 scripts/render_all.py --format vertical --quality production --no-manifest
python3 scripts/render_companion_animations.py --format vertical --quality production
python3 scripts/export_previews.py --format vertical
python3 scripts/render_all.py --manifest-only
python3 scripts/verify_release.py --decode-videos
```

Both preview collections must exist before writing the root manifest. A fresh
clone can run `verify_release.py --decode-videos` without any local masters.
Add `--masters` after rendering both orientations to check all 24 local masters.
Use `--only <stem>` repeatedly to rebuild a subset. Portrait drafts remain in
ignored `frames/draft/vertical/`, at 480×854 and 30 fps; companion smoke clips
use four frames and the `_smoke` suffix.

## Composition and timing

The cinematic portrait renderer consumes the original scene geometry and event
samples. It does not crop a landscape video or duplicate the physics model.
The statistical companions place the direction disk above the histogram.

Tracks-to-modulation uses a native 1000×1000 panel at (40, 150) on a 1080×1920
design grid. Tracks and reconstructed directions occupy the upper tier; the
modulation ring sits below them. A 900×240 histogram begins at (70, 1160).
All 2,000 track paths fit within this camera view. The histogram shows the
supplied response curve without the technical reference/pedestal comparison.

At any frame rate, the first forty events appear during the first 40/24 seconds.
The full N=2000 ensemble is reached at 9 seconds and held for 3 seconds.
The renderer reuses the completed hold frame without changing the timeline.
Event identity, inference fades and the illustrative detector response remain
unchanged. The 60 fps masters contain native scene frames; the 30 fps previews
select every other frame and downscale.

| Animation | Master frames (60 fps) | Preview frames (30 fps) | Duration |
|---|---:|---:|---:|
| `energy_evolution` | 540 | 270 | 9 s |
| `energy_evolution_unpolarized` | 540 | 270 | 9 s |
| `energy_evolution_direction_globe` | 540 | 270 | 9 s |
| `energy_evolution_direction_globe_unpolarized` | 540 | 270 | 9 s |
| `photoelectric_interactions` | 390 | 195 | 6.5 s |
| `gas_cell_orbit` | 300 | 150 | 5 s |
| `tracks_to_modulation_animation` | 720 | 360 | 12 s |
| `polarization_angle_animation` | 330 | 165 | 5.5 s |
| `polarization_degree_animation` | 330 | 165 | 5.5 s |
| `tracks_accumulation` | 1320 | 660 | 22 s |
| `polarization_degree` | 768 | 384 | 12.8 s |
| `polarization_angle` | 480 | 240 | 8 s |

The 16 px master watermark begins at y=1421 (74% of height); the previews
inherit its scaled size. Main portrait content stays above y=1400. These are
project layout margins; actual social-platform upload previews have not been
validated.

## Verification

The release verifier checks the exact preview inventory, dimensions, frame
counts, codecs, rates, duration, looping, attribution metadata and checksums.
It rejects tracked high-resolution media. Optional master verification checks
the ignored 1080p60 inventory and local checksums. Full decoding and visual
inspection of beginning, middle, end and accumulation transitions supplement
the numerical and renderer-contract tests.

Local draft frames, benchmarks and review images remain under ignored `frames/`.
Scientific parameters and validity limits are documented in the source,
[rendering guide](rendering.md), and [physics description](../CrossSectionDescription.md).
