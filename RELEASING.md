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
complete still, animation, preview, renderer, test, and documentation set.

## 4. Finalize the visual masters

If code affecting a scene has changed, render the complete production set:

```bash
python scripts/render_all.py --quality production
python scripts/render_companion_animations.py --quality production
python scripts/generate_gif_previews.py
```

If final media were supplied or updated separately, rebuild the manifest after
all files are in place:

```bash
python scripts/render_all.py --manifest-only
```

The expected release inventory is eleven 3840×2160 RGB PNGs, twelve H.264
`yuv420p` MP4s at 1920×1080 and 24 fps, and twelve same-stem GIF previews.
GIFs are generated only from the final MP4 masters at a maximum 960×540,
approximately 12 fps, and infinite loop. Ensure that no `.part.mp4`,
`.part.gif`, or temporary palette remains.

## 5. Verify every artifact

```bash
python scripts/verify_release.py --decode-videos
```

This verifies the manifest inventory, file sizes, SHA-256 checksums, PNG
dimensions and modes, MP4 stream metadata, a complete decode of every MP4,
and full Pillow decoding, dimensions, timing, infinite looping, and same-stem
coverage for every GIF. Review `git diff -- render_manifest.json` and confirm
that every changed checksum corresponds to an intentional final artifact.

Checksums identify the shipped masters; they do not imply byte-identical
rerenders across different VTK, GPU, font, Pillow, or FFmpeg environments.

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
