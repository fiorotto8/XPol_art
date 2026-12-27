# License scope

Copyright 2026 Davide Fiorina.

This repository deliberately separates the software license from the license
for its documentation and rendered scientific artwork.

## MIT software scope

The [MIT License](../LICENSE) applies to source code, tests, render orchestration,
continuous-integration and repository configuration, and software-support
metadata. This includes:

- `src/`, `visualization/` (except `stage.py`, see below), `scripts/`, and
  `tests/`;
- `.github/`, `.editorconfig`, `.gitattributes`, and `.gitignore`;
- `pyproject.toml`; and
- `render_manifest.json`.

## BSD-3-Clause software scope

`visualization/stage.py` is adapted from the film toolkit of the
[DirectionalDM_animations](https://github.com/fiorotto8/DirectionalDM_animations_less)
project and keeps its [BSD-3-Clause license](BSD-3-Clause.txt), copyright 2026
CYGNO animation contributors.

## CC BY 4.0 documentation and media scope

The [Creative Commons Attribution 4.0 International Public License](CC-BY-4.0.txt)
applies to the documentation and original rendered artwork. This includes:

- `README.md`, `CONTRIBUTING.md`, `RELEASING.md`, `CHANGELOG.md`,
  `CrossSectionDescription.md`, `CITATION.cff`, and this scope document;
- `docs/`;
- `figures/`; and
- `animations/`.

A suitable attribution for reused documentation or media is:

> Davide Fiorina, *xpol-art: A physics-validated visual workflow for
> photoelectric X-ray polarimetry*, version 1.0.0, 2026,
> ORCID 0000-0002-7104-257X, licensed CC BY 4.0.

Where reasonably practical, also link to the exact repository release used and
state whether the material was modified. Third-party software and trademarks
remain subject to their respective owners' terms.
