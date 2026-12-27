# Changelog

All notable user-visible changes to this project are documented here. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
release versions follow semantic versioning where applicable.

## [Unreleased]

### Added

- Six animations that tell one story: a polarized source, the emission cloud,
  one photon, many photons, the polarization angle and the polarization degree.
  They are drawn with Blender in landscape (with captions) and vertical (without),
  each with a 4K figure.
- An electron-by-electron simulation of a gas pixel detector, from the
  photoelectron to the reconstructed angle, with a self-check. It replaces the
  stylized tracks and the assumed detector response.
- A plain-language explanation of every step in the README.

### Changed

- The first visual set (12 animations, 11 figures, PyVista renderer) moved to the
  `old-animation` branch.
- One meaning per colour in every shot: pink for the electric field, gold for
  electrons, cyan for measured angles.
- The angle and degree clips loop without a jump; the other clips fade in and out.
- The moving previews are animated WebPs, 640×360 at 20 fps, instead of GIFs. The
  MP4s stay at 480p30.
- Every clip and figure carries a small credit with the author, the licence and
  the address of this repository.

### Changed in the first set

- Redesigned the three statistical companion animations in the cinematic
  palette at 1920×1080 and 24 fps with deterministic, smoothly eased motion.
- Routed draft and smoke renders to ignored temporary directories by default,
  leaving `figures/`, `animations/`, and the release manifest production-only.
- Simplified the GitHub issue forms and enabled blank issues.
- Removed the byte-identical `photoelectron_emission` compatibility copies in
  favor of the canonical `photoelectric_interactions` MP4/GIF pair.

### Fixed

- Smoothed the tracks-to-modulation buildup with frame-indexed event reveals
  and a stable reconstructed-stroke subset while preserving its eased camera
  move and nine-second accumulation plus three-second final hold.
- Faded in the fitted modulation, EVPA axis, and detector-response
  interpretation without changing the samples, estimator, or physical model.
- Made release verification enforce the documented 4K still and 1080p H.264
  animation contracts instead of trusting self-consistent manifest dimensions.

## [1.0.0] - 2026-08-25

### Added

- A validated, normalized leading-order Sauter K-shell physics layer with
  photon-frame rotations, seeded samplers, shell energetics, and an explicit
  illustrative angular-response model.
- Eleven 3840×2160 scientific-art stills covering 3-D probability volumes,
  polarized and unpolarized direction globes, photoelectric interactions, a
  transparent gas polarimeter, tracks-to-modulation, polarization phase and
  amplitude, and the complete astronomical hero composition.
- Nine 1920×1080 H.264 animations covering polarized and unpolarized energy
  evolution, complementary direction-globe views, photoelectric interactions,
  the gas-cell orbit, statistical modulation buildup, polarization angle, and
  polarization degree.
- Three complementary 1920×1080 H.264 statistical animations showing progressive
  track accumulation, polarization degree through amplitude, and polarization
  angle through phase from a top-down readout-plane view, with a
  destination-native reproducible renderer using the canonical oxygen binding
  energy and coherent fixed-latent animation sampling.
- A slower tracks-to-modulation progression with a three-second final hold and
  an explicit ideal-versus-angular-blurred detector-response comparison.
- Physics, sampling, frame, interaction, visual-contract, and histogram-overlay
  tests.
- A checksummed render manifest and independent publication-set verifier with
  an enforced 11-still/12-animation roster and optional full MP4 decoding.
- Source-checkout rendering instructions, continuous integration, contribution
  guidance, release procedures, and GitHub issue and pull-request templates.
- A lightweight physics wheel, a self-contained source distribution with the
  complete visual set, and CI installation tests for both artifacts.
- Davide Fiorina's ORCID citation metadata and scoped MIT software / CC BY 4.0
  documentation-and-media licensing.
- An AI-assisted production disclosure recording model roles and the local
  execution configuration without distributing prompts or machine-local agent
  instructions.
