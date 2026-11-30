# Contributing

rancher-platform exists so that trying Rancher, Cluster API or Rancher AI starts with a working
installation instead of an afternoon of setup. Contributions that make that easier are welcome,
and you don't need to know Kubernetes well to make one.

## Ways to help

- **Deploy it and report what broke.** A first deploy shows us the steps that confuse
  newcomers. Comment on [#138](https://github.com/mbologna/rancher-platform/issues/138) or open
  an issue.
- **Pick an issue.** [`good first issue`](https://github.com/mbologna/rancher-platform/labels/good%20first%20issue)
  marks self-contained changes, such as a Helm preset or a Fleet sample.
  [`help wanted`](https://github.com/mbologna/rancher-platform/labels/help%20wanted) has the
  rest, and [docs/roadmap.md](docs/roadmap.md) groups it by theme.
- **Improve the docs.** Each feature has a page under [docs/](docs/). If you had to read the
  code to understand something, the page is missing that.

Comment on an issue before you start, so two people don't do the same work.

## What you need

- One of: a Linux host with 4 vCPUs, 16 GB RAM and 100 GB disk; a Mac that can run a Lima VM of
  that size; or an AWS account where OpenTofu creates the instance. [docs/hosts.md](docs/hosts.md)
  covers all three.
- ansible-core 2.17 or later, and [uv](https://docs.astral.sh/uv/) for the lint tools.
- For some issues: an LLM provider or a local model (Rancher AI), or cloud credentials (Cluster
  API providers).

Start with the [README quick start](README.md#quick-start). A deploy takes about seven minutes
and every command is safe to re-run.

## Pull requests

- Install the hooks with
  `uv run --group lint pre-commit install`. They run the same checks as CI.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`,
  `fix:`, `docs:` and so on. The commit type sets the next version, so pick it with care, and
  keep one concern per commit. Don't squash; pull requests merge with merge commits.
- Don't create tags or edit versions. Releases are tagged automatically every Monday.
- CI deploys the whole stack on the GitHub runner for any change under `ansible/`, so you know
  before review whether it still works.
- A new feature gets a row in the README Features table and its own page under `docs/`;
  [docs/development.md](docs/development.md#documenting-a-feature) has the steps, and the rest of
  that page describes every check.

Contributions are licensed under the [Apache License 2.0](LICENSE).
