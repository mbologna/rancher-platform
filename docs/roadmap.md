# Roadmap

Open work, grouped by theme. Each item is a GitHub issue with the details, the files involved
and what done looks like; the issue is the source of truth, and this page only groups them.
Comment on an issue before you start. [CONTRIBUTING.md](../CONTRIBUTING.md) explains how to get
going.

## Try it

- [#138](https://github.com/mbologna/rancher-platform/issues/138) Deploy rancher-platform and
  report what broke. No Kubernetes experience needed.
- [#155](https://github.com/mbologna/rancher-platform/issues/155) Deploy on SLES 16.1, the one
  supported host nobody has tested yet.

## Rancher AI

- [#139](https://github.com/mbologna/rancher-platform/issues/139) Test Liz end to end with a
  local model, and check it in CI. Today the agent, MCP server and UI extension are verified,
  but no LLM request has been sent.
- [#140](https://github.com/mbologna/rancher-platform/issues/140) Tutorial: troubleshoot a broken
  workload with Liz.

## Cluster API and Turtles

- [#142](https://github.com/mbologna/rancher-platform/issues/142) Add providers and
  ClusterClasses for Azure, GCP, vSphere and Harvester.
- [#143](https://github.com/mbologna/rancher-platform/issues/143) Add a k3s ClusterClass.
- [#144](https://github.com/mbologna/rancher-platform/issues/144) Test a workload cluster upgrade
  through its ClusterClass.
- [#145](https://github.com/mbologna/rancher-platform/issues/145) Live-test the EKS example
  cluster.

## Platform

- [#146](https://github.com/mbologna/rancher-platform/issues/146) Helm presets for NeuVector,
  SUSE Observability and Elemental.
- [#147](https://github.com/mbologna/rancher-platform/issues/147) A multi-node management
  cluster.
- [#148](https://github.com/mbologna/rancher-platform/issues/148) More Fleet sample apps for
  multi-cluster rollouts.

## Stretch

- [#149](https://github.com/mbologna/rancher-platform/issues/149) Demo mode: deploy a curated
  feature set for workshops in one run.

Have another idea? Open an issue.
