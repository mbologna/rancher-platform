# AGENTS.md

Notes for coding agents working in this repository. [README.md](README.md) covers what it
does and how to use it, and [docs/development.md](docs/development.md) the checks and CI.

## Versioning

SemVer with the pinned Rancher as build metadata: `vX.Y.Z+up<rancher_version>`, e.g.
`v2.2.0+up2.15.3`, per the
[versioning standard](https://github.com/mbologna/.github/blob/main/VERSIONING.md).

- Never create, move or delete tags, and never edit a version to cut a release:
  auto-release tags on Mondays from the commit types (`feat` minor; `fix`, `perf`, `revert`
  patch; `!` or a `BREAKING CHANGE:` footer major) and adds the metadata from
  `rancher_version` in `ansible/group_vars/all/config.yml`.
- A change of `rancher_version` releases on its own. A Rancher minor is a breaking change:
  commit it as `feat(deps)!:` (Renovate does), so it bumps the major.
- Renovate updates every version pin and the release numbers the docs repeat ("Rancher 2.15",
  "Kubernetes v1.36", "Leap 16.1"): give a new pin a `# renovate:` marker or a custom manager in
  `renovate.json`, keep version numbers out of comments, and check with
  `npx renovate --platform=local --dry-run=lookup`. `fleet/tests/test_platform.py` also checks
  `renovate.json` (validate runs it): after changing it, run
  `cd fleet && uv run --locked --only-group fleet python -m unittest discover -s tests`.
  Supported operating systems are the latest release of each (`supported_os` in
  `ansible/main.yml`); Renovate moves them, the Lima images and `leap_version` as `feat(deps)!:`.
- `rancher_version` is the community Rancher pin that the release metadata and `fleet/platform/`
  follow; `rancher_prime_version` pins Rancher Prime. `fleet/scripts/sync-providers.py` derives
  the `# rancher-version:`, Turtles and provider pins in `fleet/platform/` from
  `rancher_version`; run it after changing `rancher_version` (Provider sync does on pull
  requests).
- A Rancher minor, a Kubernetes minor or a higher Kubernetes cap in `renovate.json` needs its row
  in `support-matrix.yaml` (docs/support-matrix.md); the `support-matrix` pre-commit hook fails
  without it.
