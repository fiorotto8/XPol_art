# Releasing

This checklist prepares a versioned physics package and its matched visual
artifact set. Run it from a clean source checkout using Python 3.11 or newer.
General headless-rendering setup and troubleshooting live in the
[rendering guide](docs/rendering.md); this file covers release-only decisions.

## 1. Confirm publication metadata

Before a public release, confirm:

- the MIT software and CC BY 4.0 documentation/media scopes in
  [LICENSES/README.md](LICENSES/README.md);
- the author, ORCID, version, and release date in [CITATION.cff](CITATION.cff);
  and
- any repository URL or DOI that has become available since the preceding
  release.

Confirm that the version in `pyproject.toml`, `render_manifest.json`,
`CITATION.cff`, the release heading in [CHANGELOG.md](CHANGELOG.md), and the
intended tag agree.

## 2. Prepare a clean environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip build
python -m pip install --editable ".[test]"
ffmpeg -hide_banner -version
ffprobe -hide_banner -version
```

Confirm that FFmpeg exposes `libx264` and that the selected VTK off-screen path
works with a draft render:

```bash
ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264
python scripts/render_all.py --quality draft --only hero
```

## 3. Validate source and package artifacts

```bash
python -m pytest
python -m build
```

The lightweight wheel contains the reusable `xpol_art` physics package. The
scene definitions and renderer are source-checkout tools and are not promised
as an installed command-line interface. The source distribution contains the
stills, 480p30 previews, renderers, tests, and documentation. Local 1080p60
masters are excluded.

## 4. Finalize masters and previews

Render changed scenes natively at 60 fps, then export both preview collections:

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

Use repeated `--only` selectors when just a subset changed. The release contains
11 RGB 3840×2160 PNGs, 24 H.264 `yuv420p` MP4s at 480p30, and 24 same-stem
480p30 GIFs. Landscape previews are 854×480; portrait previews are 480×854.
The 1920×1080 and 1080×1920 masters are 60 fps MP4s only, stored locally under
`animations/<orientation>/1080p60/` and ignored by Git.

## 5. Verify artifacts and staging

```bash
python3 scripts/verify_release.py --decode-videos
```

This works from a fresh clone and validates the complete distributable set.
Add `--masters` when checking a workstation with local 1080p60 master manifests.
The verifier rejects tracked high-resolution animation files. Inspect rendered
frames and GIF previews, including endpoints and accumulation transitions.

Stage only the 480p30 MP4s and GIFs as animation media. Keep master files,
temporary encodes and review artifacts outside commits. Review the root
manifest diff: every changed checksum must correspond to an intended preview.
Source archives must contain the same distributable set and no 1080p60 files.

## 6. Review documentation and repository state

- Check every relative gallery and artifact link in [README.md](README.md).
- Confirm that the physics limitations and coordinate conventions still match
  [CrossSectionDescription.md](CrossSectionDescription.md).
- Move the completed entries from `Unreleased` into the dated release section
  in [CHANGELOG.md](CHANGELOG.md).
- Confirm that tests, previews, stills, animations, and manifest records are the
  intended versions.
- Confirm that temporary files, caches, build output, and machine-local files
  are absent from the commit.
- Confirm that prompts, chat transcripts, `.claude/`, and every `CLAUDE.md`
  remain untracked, and that the public AI-production disclosure contains no
  credentials, private endpoints, or host-specific paths.
- Update model, tool, and hardware version details in the AI-production
  disclosure if the production workflow changed.
- Inspect the final staged diff before tagging.

## 7. Tag and publish

Create an annotated tag matching the project version, for example:

```bash
git tag -a v1.0.0 -m "xpol-art 1.0.0"
```

Use the corresponding changelog section as the release notes. Publish the tag
and release only after continuous integration succeeds and the downloadable
media match the committed manifest. After publication, do not replace files
under the same tag; issue a new version when masters or scientific content
change.
