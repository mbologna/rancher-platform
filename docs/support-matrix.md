# Support matrix

[`support-matrix.yaml`](../support-matrix.yaml) holds the rows of SUSE's support matrices that the
version pins must respect: per Rancher minor, the Kubernetes range of RKE2 and K3s, whether the
line has community and Prime releases, and the certified node operating systems; per Harvester
minor, the Rancher minors it pairs with. Each row names its source page and the date it was
checked.

[`scripts/check-support-matrix.py`](../scripts/check-support-matrix.py) runs as a pre-commit hook,
so the required `pre-commit` check fails a pull request, Renovate's included, when:

- `rancher_version` or `rancher_prime_version` names a Rancher minor that is not in the file, or
  one without community (respectively Prime) releases;
- `rke2_version`, `kind_node_version` or a Kubernetes version in a `fleet/clusters/` manifest
  falls outside the Kubernetes range of either pinned Rancher;
- the Kubernetes cap in `renovate.json` (`allowedVersions` of the RKE2 rule) lets Renovate
  propose a minor beyond that range.

A `supported_os` entry that the matrix does not list, such as an operating system release newer
than the pinned Rancher's matrix, only prints a warning: rancher-platform tests its hosts itself
([hosts.md](hosts.md)). The matrix validates openSUSE Leap through SLES.

```bash
uv run --group lint pre-commit run support-matrix --all-files        # the check
uv run --group lint pre-commit run support-matrix-tests --all-files  # its unit tests
```

Another repository that vendors rancher-platform can check its own pins: `--root` points at the
checkout, `--distribution prime` checks only `rancher_prime_version`, and `--harvester v1.9.1`
also checks the Harvester pairing.

## Refreshing the data

When SUSE publishes a matrix for a new Rancher or Harvester minor, or a patch release changes a
row:

1. Open the Rancher matrix of the line's newest patch release
   (`https://www.suse.com/suse-rancher/support-matrix/all-supported-versions/rancher-v2-16-1/`)
   and the Harvester matrix (`.../suse-harvester/support-matrix/all-supported-versions/harvester-v1-9-x/`).
2. Copy the Kubernetes range, the RKE2 and K3s node operating systems and the Harvester pairing
   into a row; set `community` and `prime` from the release notes; update `source` and `checked`.
3. Run the hooks above. A Rancher minor update then needs the new row before its pull request
   passes, and raising the Kubernetes cap in `renovate.json` needs a pinned Rancher that supports
   the new minor.

Rancher and RKE2 minor updates still wait for review; the check catches an incompatible pairing,
not a breaking change in the release itself.

Checked on 17 December 2026: the matrices of Rancher 2.15.5 and 2.16.1, and Harvester 1.9.
On 25 December 2026 Harvester 1.9 still paired with Rancher v2.15 only, and SUSE had published no
Harvester 1.10 matrix (Harvester 1.10 was a release candidate), so no Harvester release is
certified with the pinned Rancher; [the Harvester section](../fleet/README.md#harvester) of
fleet/README.md says what to deploy instead.
