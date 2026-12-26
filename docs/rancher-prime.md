# Rancher Prime

`rancher_distribution: prime` installs SUSE Rancher Prime instead of the community release: the
chart from `https://charts.rancher.com/server-charts/prime` and the images from
`registry.rancher.com`. The chart sets `systemDefaultRegistry: registry.rancher.com`, so the agents
of downstream clusters and Rancher's own charts come from there too, and RKE2 pulls its system
images from the same registry (`rke2_system_default_registry`). The registry serves these images
without credentials. `/rancherversion` then reports `"RancherPrime":"true"`, and the UI shows the
SUSE brand.

`rancher_prime_version` pins the Prime release, which Renovate updates like `rancher_version`. Prime
has patch releases the community repository lacks (2.15.4 and 2.15.5 of the 2.15 line), so the two
pins differ.

```bash
./manage.sh deploy -e rancher_distribution=prime
```

- Switching a running community deployment to Prime upgrades Rancher in place to
  `rancher_prime_version` and restarts RKE2 on each node, one at a time, to pull its images from
  the new registry. Switching back is refused when the community pin is older, because Rancher
  cannot be downgraded; restore the `pre-upgrade-*` snapshot instead.
- The image cache (`registry_cache_enabled`) does not cover `registry.rancher.com`.
- Development builds (`rancher_image_tag`) exist for the community release only.
- `fleet/scripts/check-platform.py` needs `--distribution prime` to expect the Prime release
  and the Turtles release it bundles ([fleet/README.md](../fleet/README.md)).
- The Prime chart can register Rancher with the SUSE Customer Center through its `registration`
  values, which `rancher_extra_values` passes on; keep the code in `secrets.yml`. This has not been
  tested here.

## Tested

Tested on 17 December 2026 on a three-server cluster of SUSE Linux Micro 6.2 VMs with SELinux
enforcing: `deploy -e rancher_distribution=prime` moved it from community Rancher 2.15.3 to Prime
2.15.5, with RKE2's system images from `registry.rancher.com`; Rancher ran three replicas of
`registry.rancher.com/rancher/rancher:v2.15.5` and reported `"RancherPrime":"true"`, and the next
`deploy` reported no changes. CI deploys Prime on every pull request that changes the playbook
(`e2e-prime`).

**Settings:** [Rancher](configuration.md#rancher).
