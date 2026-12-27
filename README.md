# rancher-platform

**Zero to Rancher in seven minutes.** One command deploys Rancher with Cluster API, Rancher AI
and Fleet on your Linux host, an EC2 instance or a Mac.

[![E2E](https://github.com/mbologna/rancher-platform/actions/workflows/e2e.yml/badge.svg)](https://github.com/mbologna/rancher-platform/actions/workflows/e2e.yml)
[![Lint](https://github.com/mbologna/rancher-platform/actions/workflows/lint.yml/badge.svg)](https://github.com/mbologna/rancher-platform/actions/workflows/lint.yml)
[![Version](https://img.shields.io/github/v/tag/mbologna/rancher-platform?label=version)](https://github.com/mbologna/rancher-platform/tags)

You want to try [Rancher](https://www.rancher.com/) with Cluster API or the Rancher AI
Assistant. Before you can, you need a host, an RKE2 that matches the Rancher release, and
Turtles, its providers and the AI extension wired together. rancher-platform does all of that,
so your afternoon goes to the feature you came for.

**Out of the box**, `./manage.sh deploy` gives you:

- **Rancher 2.16 on RKE2** (Kubernetes v1.37) with cert-manager, at `rancher.<ip>.sslip.io` or a
  name you choose, with a self-signed or Let's Encrypt certificate. No DNS to set up.
- **Liz, the Rancher AI Assistant:** agent, MCP server and UI extension. Pick an LLM in the UI
  and ask about your clusters.
- **Cluster API through Rancher Turtles:** the CAPRKE2 and CAPD providers, plus CAPA once you
  add AWS keys.
- **etcd snapshots** every 12 hours, optionally uploaded to S3, and restore.
- **One kubeconfig** with a context per cluster.

**One setting away:**

- ClusterClasses and example Cluster API clusters on Docker, AWS and EKS, from
  [`fleet/`](fleet/README.md)
- kind clusters imported into Rancher, or RKE2 clusters that Rancher provisions on Docker
  containers
- apps from Git repositories on every cluster with Fleet
- Monitoring, Backups, Kubewarden, Longhorn, Harbor or any other Helm chart
- guarded upgrades with a snapshot first, and Rancher release candidates, alphas or nightly
  builds
- a pull-through image cache for RKE2 and the downstream clusters

```mermaid
flowchart LR
  you["Your machine<br/>./manage.sh deploy"] -->|"Ansible over SSH"| rancher

  subgraph host["One Linux host: your own, EC2 via OpenTofu, or a Lima VM"]
    subgraph mgmt["RKE2 management cluster"]
      rancher["Rancher 2.16<br/>cert-manager, Fleet"]
      ai["Rancher AI<br/>agent, MCP server, UI"]
      turtles["Rancher Turtles<br/>CAPRKE2, CAPD, CAPA"]
      helm["Helm presets<br/>Monitoring, Longhorn, ..."]
    end
    snap[("etcd snapshots")]
    cache["Image cache<br/>for every cluster"]
    kind["kind clusters"]
    rke2d["RKE2 on Docker"]
    capd["CAPI clusters<br/>on Docker"]
  end

  aws["CAPI clusters<br/>on AWS EC2 / EKS"]
  s3[("S3")]
  git["Git repos"]

  rancher --- ai
  rancher --- turtles
  rancher -.- helm
  rancher --- snap
  snap -.->|upload| s3
  rancher -.->|imports| kind
  rancher -.->|provisions| rke2d
  turtles -.->|creates| capd
  turtles -.->|creates| aws
  git -.->|"Fleet apps"| rancher

  subgraph legend["Legend"]
    on["on by default"]
    off["one setting away"]
  end

  classDef opt stroke-dasharray: 5 5
  class helm,cache,kind,rke2d,capd,aws,s3,git,off opt
```

**Runs where you are:** a host you have (openSUSE Leap 16, SLES 15 SP7, Ubuntu), an EC2
instance that OpenTofu creates, or a Lima VM on your Mac.

**Keeps working:** plain Ansible, OpenTofu and Fleet, with no wrapper to learn. Every version is
pinned in [`config.yml`](ansible/group_vars/all/config.yml) and
[`fleet/platform/`](fleet/platform/) and kept current by Renovate, and CI deploys the whole stack
on every pull request that changes it and on Rancher's nightly build every Monday.

> **Hack Week 26:** rancher-platform is a
> [Hack Week project](https://hackweek.opensuse.org/26/projects/rancher-platform-the-full-rancher-stack-cluster-api-and-rancher-ai-included-on-one-host-in-seven-minutes).
> Join it, or pick an issue from the [roadmap](docs/roadmap.md).

[Features](#features) links to a page for each.

## Quick start

Run the commands from the repository root unless noted. All of them are safe to re-run.

1. Get a Linux host you can SSH into as root or with passwordless sudo: openSUSE Leap 16.1
   (standard or Immutable mode), SLES 16.1, SUSE Linux Micro 6.2 or Ubuntu 26.04, with 4 vCPUs,
   16 GB RAM, 100 GB disk and ports 80 and 443 reachable from your browser. Use one of three
   options, described in [docs/hosts.md](docs/hosts.md):

   ```bash
   # A host you have: set ansible_host
   cp ansible/inventory/hosts.yml.example ansible/inventory/hosts.yml
   # A new EC2 instance (OpenTofu or Terraform 1.6+): set region, SSH key, source CIDRs
   cp terraform/terraform.tfvars.example terraform/terraform.tfvars
   tofu -chdir=terraform init && tofu -chdir=terraform apply
   # A Lima VM on a Mac: manage.sh then uses its inventory, inventory/lima.yml
   ./local/lima.sh up
   ```

2. Install Rancher. You need ansible-core 2.17 or later (the playbook checks). Set `rancher_bootstrap_password`
   (12 or more characters) in `secrets.yml`, then deploy from `ansible/`, where every
   `./manage.sh` command runs:

   ```bash
   cd ansible
   cp group_vars/all/secrets.yml.example group_vars/all/secrets.yml
   ./manage.sh install   # pinned Ansible collections, from GitHub
   ./manage.sh deploy
   ```

   Open `https://<rancher_hostname>` and log in as `admin`.

3. Optionally, add clusters and apps. Each name in `downstream_clusters` becomes a kind cluster
   `rp-<name>` imported into Rancher; the [features](#features) cover RKE2 clusters provisioned
   by Rancher, Fleet apps, Helm charts and Cluster API. Set the lists in `config.yml` to keep
   them.

   ```bash
   ./manage.sh deploy -e '{"downstream_clusters": ["dev", "staging"]}'
   ```

4. Use the clusters. `deploy` writes a kubeconfig with an `admin` token valid for 30 days;
   `./manage.sh kubeconfig` replaces it.

   ```bash
   export KUBECONFIG=~/.kube/rancher-platform.yaml
   kubectl config get-contexts   # <host>, <host>-dev, <host>-staging
   ```

5. Tear it down with `tofu -chdir=terraform destroy` (AWS) or `./local/lima.sh down` (Lima).
   On your own host, follow [docs/operations.md](docs/operations.md#tear-it-down).

[docs/operations.md](docs/operations.md) lists every `./manage.sh` command and covers the
kubeconfig, tearing down and troubleshooting.

## Features

Turn a feature on in [`config.yml`](ansible/group_vars/all/config.yml), per host in the
inventory, or for one run with `-e`. Each page explains the settings, caveats and what was tested.

| Feature | What it gives you | Default |
|---|---|---|
| [Rancher Prime](docs/rancher-prime.md) | SUSE Rancher Prime, with Rancher's and RKE2's images from registry.rancher.com, instead of the community release. | off |
| [Rancher AI](docs/rancher-ai.md) | Liz, the Rancher AI Assistant: agent, MCP server and UI extension; you configure the LLM in the UI. | on |
| [Downstream clusters](docs/downstream-clusters.md) | kind clusters imported into Rancher, or RKE2 clusters that Rancher provisions on Docker containers to test custom-cluster provisioning. | off |
| [Fleet apps](docs/fleet-apps.md) | Apps from Git repositories on every cluster, four samples, a staged rollout from dev to test clusters, and Ingresses at `http://<app>.<ip>.sslip.io`. | off |
| [Cluster API](docs/cluster-api.md) | CAPI providers for [Rancher Turtles](https://turtles.docs.rancher.com/), with ClusterClasses and example clusters on Docker (RKE2 and k3s), AWS and EKS in [`fleet/`](fleet/README.md); the preferred way to run RKE2 on Docker. | on |
| [Helm charts](docs/helm-charts.md) | Charts on the Rancher cluster; presets for Monitoring, Backups, Kubewarden, Longhorn and Harbor. | off |
| [Multi-node](docs/multi-node.md) | Three RKE2 servers for Rancher high availability, agents for capacity, and a kube-vip virtual IP. | one host |
| [Snapshots and restore](docs/snapshots.md) | etcd snapshots every 12 hours and on demand, optional S3 upload, and restore. | on |
| [Upgrades and development builds](docs/upgrades.md) | Guarded upgrades with a snapshot first; release candidates, alphas and nightly `head` builds. | |
| [Image cache](docs/image-cache.md) | A pull-through cache on the host for RKE2 and the downstream clusters. | off |

[docs/configuration.md](docs/configuration.md) lists every setting and credential.
[docs/development.md](docs/development.md) covers pre-commit, CI, releases and how to document
a new feature.

## Why not an existing tool

- [tf-rancher-up](https://github.com/rancher/tf-rancher-up) (Rancher's Terraform modules)
  provisions cloud VMs with RKE2 or k3s plus Rancher, with Longhorn and backup add-ons. It
  can't install on a host you have or a Lima VM.
- It has no kind import, no RKE2 clusters provisioned on Docker, and no Turtles and Cluster API
  with ClusterClasses.
- It has no Rancher AI, no etcd snapshot restore, no stepwise upgrades and no image cache.
- [quickstart](https://github.com/rancher-archives/quickstart) (Rancher's quick start
  Terraform) is archived.

Checked 2026-11-23.

## Versioning

Tags are this project's own SemVer with the Rancher version it deploys as build metadata:
`v2.2.0+up2.15.3` deploys Rancher 2.15.3. The version follows the commits, and a Rancher minor
is a breaking change, so `v3.0.0+up2.16.0` would follow. A Rancher patch alone releases a patch.
Check out a tag to deploy exactly that combination. See the
[versioning standard](https://github.com/mbologna/.github/blob/main/VERSIONING.md); every
release since `v1.0.0+up2.15.2` carries the metadata.

Contributions are welcome, including reports from a first deploy:
[CONTRIBUTING.md](CONTRIBUTING.md) explains how to start and [docs/roadmap.md](docs/roadmap.md)
lists open work.

Licensed under the [Apache License 2.0](LICENSE).
