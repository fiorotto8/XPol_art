## Summary

Describe the scientific, visual, or workflow outcome of this change.

## Change type

- [ ] Physics or sampling
- [ ] Detector response
- [ ] Rendering or animation
- [ ] Tests or validation
- [ ] Documentation or repository infrastructure
- [ ] Publication artifacts or manifest

## Physics and visual contract

- Relevant `CrossSectionDescription.md` section(s):
- Coordinate, polarization, or detector-response implications:
- Why the implementation preserves the separation between validated physics
  and rendering:

Write `Not applicable` where appropriate.

## Validation performed

- [ ] `python -m pytest`
- [ ] Affected scenes rendered at draft quality
- [ ] Production masters regenerated where required
- [ ] `python scripts/render_all.py --manifest-only` run after final media changes
- [ ] `python scripts/verify_release.py --decode-videos` passed when publication artifacts changed

Commands, platform, and notable results:

```text

```

## Visual evidence

Add before/after images, frame extracts, or timestamps for visual changes.

## Artifact impact

List every added, removed, renamed, or changed file under `figures/` and
`animations/`, plus any corresponding manifest or README inventory changes.

## Final checklist

- [ ] The change is focused and contains no unrelated generated files.
- [ ] New or changed physics behavior has regression coverage.
- [ ] Stochastic output remains explicitly seeded and reproducible where applicable.
- [ ] Photons still enter from the top and the readout remains at the bottom in detector scenes.
- [ ] Documentation uses repository-relative links and states model limitations accurately.
- [ ] No interrupted `.part.mp4`, cache, build, or machine-local file is included.
- [ ] User-visible changes are recorded in `CHANGELOG.md` when appropriate.

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the complete contribution contract.
