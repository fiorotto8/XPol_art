# Contributing

Contributions are welcome when they preserve the separation between validated
physics and artistic rendering. A visually appealing result is not sufficient
if it changes the sampled distribution, and a correct calculation is not by
itself a finished visual deliverable.

## Before starting

1. Read [CrossSectionDescription.md](CrossSectionDescription.md), the physics
   source of truth.
2. Check existing issues, then open a bug report, feature request, or blank
   issue when a change would benefit from discussion. Only a clear problem
   description or requested change is required; reproduction details,
   environment, motivation, evidence, and physics context are optional.
3. Keep each pull request focused. Separate physics changes, rendering changes,
   documentation changes, and large regenerated media when practical.

## Development setup

Use Python 3.11 or newer from a source checkout:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --editable ".[test]"
python -m pytest
```

Rendering also requires Blender 5.3 and `ffmpeg` and `ffprobe` on `PATH`, with
`libx264`. See the [rendering guide](docs/rendering.md).

## Change contracts

### Physics and sampling

- Treat [CrossSectionDescription.md](CrossSectionDescription.md) as
  authoritative for equations, normalization, frames, signs, and validity.
- Keep microscopic angular physics in `src/xpol_art/`. Detector response must
  remain explicit and separate from the microscopic cross section.
- Preserve the photon-local right-handed frame and rotate samples into the
  visible lab frame; do not redefine the distribution for a camera view.
- Add or update tests for normalization, limiting cases, angular moments,
  Stokes/frame rotations, deterministic seeds, and error handling as relevant.
- Document approximations and their validity instead of presenting an
  illustrative model as a precision transport calculation.

### Rendering and animation

- Consume densities, samples, frame rotations, and response models from
  `xpol_art`; do not duplicate cross-section equations in `visualization/`.
- Preserve the established spatial convention: photons enter from the top and
  the readout plane is at the bottom.
- Keep randomness reproducible. New stochastic scenes need explicit,
  deterministic seeds and a testable relationship to the underlying sampler.
- Use draft renders for iteration and include before/after stills or short
  frame extracts in the pull request when the visual result changes.
- Keep one meaning per colour: pink for the electric field, gold for electrons,
  cyan for measured angles.
- Keep every moving quantity a plain function of time, so any frame can be drawn
  alone. Captions and on-screen numbers live in `visualization/story.py`.

### Documentation

- Use repository-relative links so documentation works in forks and source
  archives.
- Do not commit private prompts, chat transcripts, machine-local agent
  instructions, credentials, endpoints, or host-specific configuration. Public
  production disclosures may identify tools, model versions, and relevant
  hardware without publishing that private working context.
- Distinguish microscopic emission, stylized track transport, detector
  response, and reconstructed observables in prose as clearly as the code does.
- Update the delivered-artifact tables when files are added, removed, renamed,
  or materially changed.

## Validation

Every change should run the automated tests:

```bash
python -m pytest
```

For renderer changes, draw the affected shot at draft quality:

```bash
python scripts/render_all.py --only NAME
```

Drafts go to the ignored `frames/draft/` folder and never replace release
artifacts.

If committed publication artifacts change, render the intended production
outputs, regenerate the manifest, and perform full verification:

```bash
python scripts/render_all.py --quality production --only NAME
python scripts/render_all.py --quality production --format vertical --only NAME
python scripts/render_all.py --stills --only NAME
python scripts/export_previews.py --format landscape --only NAME
python scripts/export_previews.py --format vertical --only NAME
python scripts/export_manifest.py
python scripts/verify_release.py --decode-videos
```

Do not edit hashes or media metadata in `render_manifest.json` by hand. Do not
commit interrupted `.part.mp4` files. Production media changes should be
intentional and should remain limited to the scenes affected by the pull
request.

## Pull requests

Complete the pull-request template, including:

- the scientific or visual reason for the change;
- tests and render checks performed;
- affected figures, animations, and manifest records;
- physics-source sections consulted when conventions or distributions change;
- visual evidence for rendering changes.

Maintainers use the checklist in [RELEASING.md](RELEASING.md) for publication
sets. User-visible changes belong in [CHANGELOG.md](CHANGELOG.md).
