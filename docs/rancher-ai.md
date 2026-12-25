# Rancher AI

Each host's Rancher gets
[Liz, the Rancher AI Assistant](https://documentation.suse.com/cloudnative/rancher-ai/1.2.0/en/quick-start.html):
the agent and MCP server in `cattle-ai-agent-system`, and the UI extension in
`cattle-ui-plugin-system`. Reload the Rancher UI after installation, then configure a provider and
model under **Global Settings → AI Assistant**. No Ollama server, model or provider credentials
are installed. Later deploys keep the provider settings and credentials saved through the UI.

AI 1.2's agent chart declares Rancher v2.16 and v2.17 and Kubernetes v1.35 to v1.37 in its
[catalogue annotations](https://github.com/rancher/rancher-ai-agent/blob/v1.2.0/chart/agent/Chart.yaml).
This project installs it directly with Helm on the pinned Rancher 2.16 and Kubernetes v1.36; e2e
checks agent and MCP readiness and UI extension loading there. LLM requests have not been tested.
The [UI extension](https://github.com/rancher/ui-plugin-charts/blob/main/charts/rancher-ai-ui/1.2.0/Chart.yaml)
is marked Prime-only.

`rancher_ai_agent_version` pins the upstream release, because its tags have the dates
Renovate's age gates need. SUSE ships the agent chart only on registry.suse.com, packaged per
Rancher minor (`111.0.0+up1.2.0` for 1.2.0 on the 2.16 line) with no dates. At deploy time the role
lists that registry's tags and installs the newest package of the pinned release for
`rancher_version`'s minor. It fails when SUSE hasn't packaged the release yet, so a Renovate
update ahead of SUSE stays red in e2e until the package appears.

`rancher_ai_enabled: false` stops `deploy` managing AI and leaves an
existing installation in place.

**Settings:** [Rancher](configuration.md#rancher) (`rancher_ai_enabled`).
