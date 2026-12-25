# Helm charts

`helm_charts` installs charts on the Rancher cluster, in list order. Each entry is
`{name, repo, namespace}`, with optional `chart` (default `name`), `version` and `values`. An OCI
chart sets `chart: oci://<registry>/<path>` and no `repo`.
Removing an entry uninstalls the release on the next deploy; releases installed by other means
are left alone.

```yaml
helm_charts: "{{ helm_charts_monitoring + helm_charts_backup }}"
```

The presets pin their chart versions in `config.yml`:

- `helm_charts_monitoring`: Rancher Monitoring (Prometheus, Grafana and Alertmanager, about 2 GB
  of RAM), shown under *Monitoring* in the Rancher UI.
- `helm_charts_backup`: the Rancher Backups operator. It needs an S3 bucket or a storage location
  in each `Backup` resource before it can save anything.
- `helm_charts_kubewarden`: the Kubewarden policy engine with its default PolicyServer and no
  policies. It uses the cert-manager that is already installed.
- `helm_charts_longhorn`: Longhorn block storage, one replica per volume. Its StorageClass
  `longhorn` is not the default. The deploy installs `open-iscsi` and the NFS client on the host
  and starts `iscsid`.
- `helm_charts_harbor`: a Harbor registry at `http://harbor.<ip>.sslip.io`, for testing private
  registries. Log in as `admin` with `harbor_admin_password` from `secrets.yml`, which defaults to
  `rancher_bootstrap_password`. Data lives in `emptyDir` volumes and is lost when a pod restarts.
  Harbor needs about 2 GB of RAM.
- `helm_charts_elemental`: the Elemental operator and its CRDs from `registry.suse.com`. Machines
  booted from an Elemental image (SUSE Linux Micro) register with Rancher through a
  `MachineRegistration`, and Rancher installs RKE2 or K3s on them. The operator needs Rancher v2.14
  or later and about 60 MB of RAM. Its UI is the *SUSE OS Management* extension, in the official
  extensions repository that Rancher's *Extensions* page offers to add.

An entry can set `reuse_secret_values: [{secret, key, value}]` for a chart that generates keys or
passwords on every render. The deploy reads the value from that Secret and passes it back at the
dotted `value` path, so a rerun leaves the release unchanged. The Harbor preset uses it.

**Settings:** [Fleet apps and Helm charts](configuration.md#fleet-apps-and-helm-charts).
