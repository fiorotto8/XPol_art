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

Rendering also requires `ffmpeg` and `ffprobe` on `PATH`, an FFmpeg build with
`libx264`, suitable fonts, and a working VTK off-screen backend. See the
[rendering guide](docs/rendering.md) for Ubuntu, WSL, EGL, Xvfb, and output
routing.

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
- Retain minimal scientific annotation, controlled color, depth, transparency,
  and lighting rather than default plotting aesthetics.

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

For renderer changes, smoke-test the affected scene at draft quality:

```bash
python scripts/render_all.py --quality draft --only NAME
python scripts/render_companion_animations.py --quality draft --only NAME
```

These commands write under ignored `frames/draft/` paths by default and do not
replace canonical release artifacts. Use `--output-dir` for another temporary
destination.

If committed publication artifacts change, render the intended production
outputs, regenerate the manifest, and perform full verification:

```bash
python scripts/render_all.py --quality production --only NAME
python scripts/render_companion_animations.py --quality production --only NAME
python scripts/render_all.py --manifest-only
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
