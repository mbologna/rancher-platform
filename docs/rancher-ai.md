# Rancher AI

Each host's Rancher gets
[Liz, the Rancher AI Assistant](https://documentation.suse.com/cloudnative/rancher-ai/1.1.0/en/quick-start.html):
the agent and MCP server in `cattle-ai-agent-system`, and the UI extension in
`cattle-ui-plugin-system`. Reload the Rancher UI after installation, then configure a provider and
model under **Global Settings → AI Assistant**. No Ollama server, model or provider credentials
are installed. Later deploys keep the provider settings and credentials saved through the UI.

AI 1.1's agent chart declares Rancher versions from 2.13 and Kubernetes <1.35 in its
[catalogue annotations](https://github.com/rancher/rancher-ai-agent/blob/v1.1.1/chart/agent/Chart.yaml),
although the quick start says 2.13 or above. This project installs it directly with Helm on the
pinned Rancher 2.15 and Kubernetes v1.36. Agent and MCP readiness and UI extension loading
were verified on that platform; LLM requests have not been tested. The
[UI extension](https://github.com/rancher/ui-plugin-charts/blob/main/charts/rancher-ai-ui/1.1.0/Chart.yaml)
is marked Prime-only.

`rancher_ai_agent_version` pins the upstream release (1.1.1), because its tags have the dates
Renovate's age gates need. SUSE ships the agent chart only on registry.suse.com, packaged per
Rancher minor (`110.0.1+up1.1.1` for 1.1.1 on Rancher 2.15) with no dates. At deploy time the role
lists that registry's tags and installs the newest package of the pinned release for
`rancher_version`'s minor. It fails when SUSE hasn't packaged the release yet, so a Renovate
update ahead of SUSE stays red in e2e until the package appears.

`rancher_ai_enabled: false` stops `deploy` managing AI and leaves an
existing installation in place.

**Settings:** [Rancher](configuration.md#rancher) (`rancher_ai_enabled`).
