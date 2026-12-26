# Fleet cluster templates

Fleet bundles that create Kubernetes clusters from a Rancher management cluster with Cluster API
(CAPI). This directory holds ClusterClasses, a shared AWS identity, example clusters, and in
[`harvester/`](harvester/) a ClusterClass and an example for Harvester VMs.
Rancher Turtles imports each cluster into Rancher once it is ready.

The rest of this repository ([README](../README.md)) deploys the management cluster and installs
the CAPI providers with the values in [`platform/`](platform/). Until 2026-11-19 this directory
was the separate rancher-fleet-clusters repository, now archived with its history.

| Example | Class | Infrastructure | Nodes |
|---|---|---|---|
| [`docker-rke2-example`](clusters/docker-rke2-example/cluster.yaml) | `docker-rke2-v136` | Docker containers on the management host (development only) | 1 control plane, 1 worker |
| [`docker-k3s-example`](clusters/docker-k3s-example/cluster.yaml) | `docker-k3s-v136` | Docker containers on the management host (development only) | 1 control plane, 1 worker |
| [`aws-rke2-example`](clusters/aws-rke2-example/cluster.yaml) | `aws-rke2-v136` | EC2 with an internal NLB | 1 control plane, 2 workers |
| [`aws-eks-example`](clusters/aws-eks-example/cluster.yaml) | none | EKS with a managed node group | managed |
| [`harvester-rke2-example`](harvester/example/cluster.yaml) | `harvester-rke2` | Harvester VMs behind a Harvester load balancer | 1 control plane, 1 worker |

Registering the GitRepo applies every example under `clusters/`. Once their `REPLACE_WITH_*`
values are filled in, the AWS examples create billable EC2 instances, load balancers, EKS control
planes and storage. Delete the examples you do not want from your fork first. The GitRepo leaves
out `harvester/`, whose resources exist only where the Harvester provider runs; see
[Harvester](#harvester).

## Versions

| Component | Pinned in | Set by |
|---|---|---|
| Rancher, on management Kubernetes v1.34–v1.36 | [`turtles-values.yaml`](platform/turtles-values.yaml) `rancher-version` | `rancher_version` in [`config.yml`](../ansible/group_vars/all/config.yml), which Renovate updates |
| Rancher Turtles | [`turtles-values.yaml`](platform/turtles-values.yaml) `chart-version` | the Rancher release |
| CAPI core | [`turtles-values.yaml`](platform/turtles-values.yaml) | the Turtles catalogue |
| Docker (CAPD), AWS (CAPA) and RKE2 (CAPRKE2) providers | [`providers-values.yaml`](platform/providers-values.yaml) | the Turtles catalogue |
| k3s bootstrap and control plane providers v0.5.1 | [`k3s-providers.yaml`](platform/k3s-providers.yaml) | Renovate |
| Harvester provider (CAPHV) v0.10.1 | [`harvester-provider.yaml`](platform/harvester-provider.yaml) | Renovate |
| Workload RKE2 v1.36.8+rke2r1 | the cluster manifests | Renovate, patches |
| Workload k3s v1.36.7+k3s1 | [`docker-k3s-example`](clusters/docker-k3s-example/cluster.yaml) | Renovate, patches |
| AWS cloud controller manager v1.36.1 | [`aws-ccm-v136.yaml`](clusterclasses/aws-rke2/aws-ccm-v136.yaml) | Renovate, patches automerge |
| Docker node image kindest/node:v1.36.4 | [`docker-rke2-example`](clusters/docker-rke2-example/cluster.yaml) | Renovate, patches |

Apart from the k3s and Harvester providers, which the catalogue does not list, Rancher is the only provider
stack version chosen by hand or by Renovate, and it has one pin:
`rancher_version` in the Ansible [`config.yml`](../ansible/group_vars/all/config.yml), the
release that `deploy` installs and that release tags record. Each Rancher release bundles one
Turtles release (`turtlesVersion` in its `build.yaml`), and each Turtles release has a
[provider catalogue][catalog] naming the core CAPI and provider releases it is tested with.
[`scripts/sync-providers.py`](scripts/sync-providers.py) reads `rancher_version`, fetches both
files at their release tags and rewrites the `rancher-version`, Turtles and provider pins in
`platform/` to match:

```bash
python3 scripts/sync-providers.py          # rewrite the pins
python3 scripts/sync-providers.py --check  # report drift, change nothing
```

Set `GITHUB_TOKEN` to read GitHub with your rate limit instead of the anonymous one. CAPI
resources use the `v1beta2` API.

Live-tested on 17 October 2026: the Docker and AWS RKE2 examples reached `Available` and were
imported into Rancher. On 17 December 2026 the Docker k3s example did the same, and a pod ran
on it. On 18 December 2026 the `harvester-rke2` class, with the example's settings and SLES 16.0
nodes, built a cluster on Harvester 1.9.1 under Rancher Prime 2.15.5 that reached `Available`,
was imported, and ran a pod. On 19 December 2026, with `harvesterCloudProvider`, a `LoadBalancer`
Service got a Harvester load balancer from an IPPool and served a file from a `harvester` volume;
the cluster then rolled all machines to a new node size, scaled to three control plane nodes and
two workers and back, and was deleted (after the CAPRKE2 restart below). The EKS example has not
been live-tested.

## Quick start

1. **Deploy the management cluster** with this repository's Ansible, which installs the
   providers by default. Add `capa_aws_access_key_id` and `capa_aws_secret_access_key` to its
   `secrets.yml` to get the AWS provider; without them only the Docker and RKE2 providers are
   installed.

   ```bash
   ./manage.sh deploy
   ```

2. **Fork this repository and configure the examples** under `fleet/`. Replace every `REPLACE_WITH_*` value
   (see [AWS](#aws)) or delete the examples you do not need. Commit and push: Fleet reads the
   remote branch, not local files.

3. **Validate** the manifests and the management cluster, from `fleet/`. Both checks are read-only.

   ```bash
   python3 scripts/validate-repo.py --schemas --deployment-check
   python3 scripts/check-platform.py --context <management-context>
   ```

   The first fails while placeholders remain. The second checks provider versions and
   ownership, controller availability, feature flags, CRDs, Rancher's `server-url`, and that
   no example cluster name already exists. It does not test AWS permissions or networking.
   Add `--without aws` when the deploy had no AWS credentials, `--without docker` when it
   ran without CAPD, and `--with harvester` when it installed the Harvester provider. On
   Rancher Prime, add `--distribution prime`: Rancher then runs `rancher_prime_version` and the
   Turtles release it bundles, which Rancher's `rancher-turtles-version` setting names, instead
   of the community pins in `platform/turtles-values.yaml`. The management Kubernetes range
   comes from the Rancher line's row in [`support-matrix.yaml`](../support-matrix.yaml).

4. **Register the GitRepo.** Point `spec.repo` and `spec.branch` in
   [`gitrepo.yaml`](gitrepo.yaml) at your fork (its paths are already under `fleet/`), then
   apply it:

   ```bash
   kubectl --context <management-context> apply -f gitrepo.yaml
   kubectl --context <management-context> get bundles -n fleet-local
   kubectl --context <management-context> get clusters -A
   ```

   The Ansible deploy can do this step instead: add `fleet_apps_capi_templates` to
   `fleet_apps` (see [Cluster API](../docs/cluster-api.md)), pointing its
   `repo` at your fork.

Fleet applies the identity, the ClusterClasses and then the clusters, in dependency order.
The dependency names include the GitRepo name, `capi-cluster-templates`; rename both together.
`keepResources: true` keeps CAPI clusters when the GitRepo is deleted or its paths change.

An installation that already runs these clusters or older provider versions needs the staged
upgrade in [docs/migration.md](docs/migration.md), not a fresh install.

## AWS

Create CAPA's IAM roles once per account, with a `clusterawsadm` release matching CAPA:

```bash
clusterawsadm bootstrap iam create-cloudformation-stack
```

CAPA reads two Secrets in `capa-system`. The Ansible deploy creates both from `secrets.yml`.

| Secret | Keys | Used by |
|---|---|---|
| `capa-credentials` | `AWS_B64ENCODED_CREDENTIALS`: a base64 AWS shared-credentials file | CAPA controller |
| `cluster-identity` | `AccessKeyID`, `SecretAccessKey` | `AWSClusterStaticIdentity` `cluster-identity`, usable from the `default` namespace |

**Network.** The RKE2 class puts the Kubernetes API behind an internal NLB, so the
management cluster needs a route into the workload VPC. The simplest layout reuses the
management host's VPC: set `vpcID`, a public `subnetID`, `publicIP: true`, and the VPC CIDR in
both `nodeCIDRs` and `apiServerAllowedCIDRs`. Otherwise connect the VPCs by peering or VPN.
A CAPA-created VPC uses `10.0.0.0/16`, which must not overlap the management, pod or service
networks. Nodes need outbound internet access to download RKE2 and images.

**EKS** needs a VPC and at least two subnets in different availability zones, and a
Kubernetes version that EKS currently offers in the region.

## Harvester

The Harvester provider ([CAPHV][caphv]) creates the nodes as VMs on a Harvester cluster. The
Ansible deploy installs it once `capi_harvester_kubeconfig` in `secrets.yml` holds a kubeconfig
for Harvester, and stores that kubeconfig as the `harvester-identity` Secret in `default`, the
namespace the `harvester-rke2` class reads it from. CAPHV and the cluster's nodes connect to the
server in it, so the address must be reachable from the management cluster's pods and from the
VM network. Use a service account token: tokens Rancher issues expire after at most 90 days.

SUSE has not certified Harvester with the pinned Rancher 2.16: its
[Harvester 1.9 support matrix][harvester-matrix] pairs Harvester 1.9 with Rancher 2.15 only, and
Harvester 1.10 is still a release candidate. The `harvester-rke2` class was last tested on
Harvester 1.9.1 under Rancher Prime 2.15.5. For a certified pairing, deploy
`v3.6.1+up2.15.3`, the last release on Rancher 2.15, until SUSE publishes a Harvester matrix
that lists Rancher 2.16. `scripts/check-support-matrix.py --harvester <version>` reports the
pairing ([support-matrix.md](../docs/support-matrix.md)).

On Harvester, create before the first cluster:

- a VM network that the management cluster reaches and that gives the VMs addresses by DHCP;
- a cloud image with cloud-init, such as SLES 16.0 Minimal-VM Cloud;
- a KeyPair for SSH to the nodes;
- an IPPool for the control plane load balancers, from which the management cluster and the
  nodes reach the API (`loadBalancerIpPool`). Without one the load balancer asks for an address
  by DHCP on Harvester's management network.

Harvester's kube-vip binds every load balancer address to the management interface. When the
IPPool is on a VLAN that the management network does not reach, give each load balancer Service
the annotation `kube-vip.io/serviceInterface: <bridge>.<vlan>` before kube-vip first sees it; a
`MutatingAdmissionPolicy` on Harvester can add it to Services labelled
`loadbalancer.harvesterhci.io/servicelb` whose address lies in that VLAN.

With `capi_providers_harvester_enabled`, `fleet_apps_capi_templates` adds
`fleet/harvester/clusterclass` to the GitRepo's paths. Copy
[`harvester/example`](harvester/example/cluster.yaml) with your values into a path of your own
and add that path too.

## Cluster classes

Published templates are immutable; a change needs a new class name. The `-v136` classes are
for new clusters. The original `aws-rke2` and `docker-rke2` classes stay for clusters that
already use them.

AWS RKE2 (`aws-rke2-v136`) variables:

| Variable | Default | Meaning |
|---|---|---|
| `region` | `eu-west-1` | AWS region |
| `amiID` | required | Base OS AMI; CAPRKE2 installs RKE2 at boot |
| `sshKeyName` | empty | EC2 key pair |
| `controlPlaneMachineType`, `workerMachineType` | `t3.large` | Instance types |
| `cni` | `calico` | RKE2 CNI |
| `awsClusterIdentityName` | `cluster-identity` | AWS identity |
| `vpcID`, `subnetID` | empty | Existing network; set both or neither |
| `publicIP` | `false` | Public node addresses |
| `apiServerAllowedCIDRs` | required | Clients allowed to reach the API load balancer |
| `nodeCIDRs` | required | Private node addresses |

Nodes take their hostnames from IMDSv2 and run the AWS cloud controller manager, which a
ClusterResourceSet installs on clusters labelled `ccm: aws-v136` and `ccm-version: "1.36"`. The
legacy `ccm: aws` label selects the old apply-once payload.

Docker RKE2 (`docker-rke2-v136`) and Docker k3s (`docker-k3s-v136`) take one variable,
`dockerImage`, the `kindest/node` image. CAPD needs a Docker network called `kind` that pods
can reach; the Ansible deploy creates it. On a multi-node management cluster only the first
server reaches it ([#188](https://github.com/mbologna/rancher-platform/issues/188)).

Docker k3s uses the k3s providers from [k3s-io/cluster-api-k3s][k3s-provider]. They implement
the `v1beta1` provider contract, which core CAPI supports until v1.16 (April 2027). Clusters run
with `cloud-provider=external`; CAPD sets each node's provider ID.

Harvester RKE2 (`harvester-rke2`) variables:

| Variable | Default | Meaning |
|---|---|---|
| `vmNetwork` | required | Harvester VM network, `namespace/name` |
| `imageName` | required | Harvester image for the boot disk, `namespace/name` |
| `sshKeyPair` | required | Harvester KeyPair, `namespace/name` |
| `diskSize` | `40Gi` | Boot disk size |
| `cpuCount`, `memorySize` | `2`, `4Gi` | Size of every node |
| `sshUser` | `sles` | The image's cloud-init user |
| `targetNamespace` | `default` | Harvester namespace for the VMs and load balancer |
| `identitySecretName` | `harvester-identity` | Secret with the Harvester kubeconfig, in the cluster's namespace |
| `loadBalancerIpPool` | empty | Harvester IPPool for the control plane endpoint; empty uses DHCP |
| `cni` | `calico` | RKE2 CNI |
| `harvesterCloudProvider` | `false` | Run the Harvester cloud provider and CSI driver |
| `cloudConfigSecretName` | `harvester-cloud-config` | Secret with their kubeconfig, key `cloud-config`, in the cluster's namespace |
| `sccRegistrationSecretName` | empty | Secret with an SCC registration code, key `regcode`; nodes register and install RKE2 from RPMs |
| `osUpdates` | `false` | With `sccRegistrationSecretName`: install SUSE patches nightly and reboot nodes one at a time with kured |
| `registryMirrors` | empty | containerd registry mirrors, as `mirrors` in RKE2's `registries.yaml` |
| `nodeSetupSecretName` | empty | Secret with a script, key `setup`, that every node runs once after RKE2 starts |

Nodes install RKE2 from its release tarball through CAPRKE2's air-gapped path, so the image
needs no package repositories. On an image with SELinux enforcing, such as SLES 16.0, RKE2 then
runs without its SELinux policy. With `sccRegistrationSecretName`, each node registers with SUSE
Customer Center first (`SUSEConnect`, with the code from the Secret's `regcode` key) and installs
RKE2 from its RPMs, `rke2-selinux` included. A systemd unit deregisters the node when its VM
powers off, which is how CAPI deletes a machine, so replaced nodes do not stay registered; a
reboot keeps the registration. Every node counts against the subscription while it exists.

CAPHV adds its own cloud-init to every node: a package step (`qemu-guest-agent`, `iptables`) in
cloud-init's final stage, before CAPRKE2's commands, and, with DHCP, a `bootcmd` that runs
`dhclient`. With `sccRegistrationSecretName` the class registers the node before the final stage,
from a `cloud-final.service` drop-in, so the package step finds SUSE's repositories. Its own
`bootcmd` entries follow CAPHV's and end with a command that succeeds, so a missing `dhclient`
(SLE 16 has NetworkManager) does not fail the module. On SLES 16.0 nodes `cloud-init status` then
reports `done` and no cloud-init unit fails. Without registration, an image without package
repositories still fails the package step.

With `osUpdates` as well, every node installs SUSE patches nightly (`zypper-patch.timer`, from
02:00 UTC with up to an hour's random delay); RKE2 comes from Rancher's repository and keeps its
version. kured, which RKE2 deploys from a HelmChart on the servers, reboots a node that needs it
(`zypper needs-rebooting`) between 03:00 and 07:00 UTC, one node at a time, after draining it;
after a 30-minute drain it reboots anyway, so a single-node cluster is not held up by disruption
budgets.

With `registryMirrors`, such as `{docker.io: {endpoint: ["http://cache.example:5001"]}}`, every
node writes the mirrors to RKE2's `registries.yaml`; containerd pulls through a mirror, a
pull-through cache for example, and from the registry itself when the mirror fails.

With `nodeSetupSecretName`, every node writes the Secret's `setup` key to
`/var/lib/rancher/node-setup` and runs it once, as root, after RKE2 starts: a place for what a site
adds to its nodes, such as a security agent, without a custom image. A failing script is logged in
the node's cloud-init output and does not fail the node. Nodes created before the Secret changes
keep the old script; a rollout replaces them.

With `harvesterCloudProvider: true` the servers run with `cloud-provider-name: harvester`, and RKE2
deploys the Harvester cloud provider and CSI driver it bundles. On nodes where RKE2 runs with
its SELinux policy the cloud provider, confined, cannot read the cloud-config file on the node,
so a script on the servers also stores it as the Secret `kube-system/harvester-cloud-config`,
which the cloud provider reads; and the CSI driver's controller sidecars run as `spc_t`, because
SELinux keeps confined containers from the driver's socket on the node. `LoadBalancer` Services then get
Harvester load balancers, named after the cluster, and the `harvester` StorageClass gives
volumes on Harvester's storage. Both read a kubeconfig that every node gets from the
`cloudConfigSecretName` Secret (key `cloud-config`), whose current context sets the Harvester
namespace of the cluster's VMs. Bind its user to Harvester's `harvesterhci.io:cloudprovider` and
`harvesterhci.io:csi-driver` ClusterRoles. CAPHV can generate such a kubeconfig
(`updateCloudProviderConfig`), but it writes Harvester's VIP into it, which the VM network may not
reach; this class leaves that option unused. A Service takes an address from an IPPool with the
annotation `cloudprovider.harvesterhci.io/ipam: pool`; the default asks DHCP on Harvester's
management network. Without the cloud provider, CAPHV sets each node's provider ID itself, and
the cluster has neither. The default node size, 2 vCPUs and 4 GiB, is too small once the cloud
provider and CSI driver run: a single control plane node reached a load average of 19 and
answered only some API requests. Give the nodes at least 4 vCPUs and 8 GiB. Deleting a cluster
leaves on Harvester the load balancers and volumes its cloud provider and CSI driver created:
delete the cluster's `LoadBalancer` Services and PersistentVolumeClaims first, or remove them on
Harvester afterwards.

Two problems stop control plane rollouts and scale-downs; the CronJob
`caphv-system/caphv-rollout-unstick`, which `harvester-provider.yaml` installs with the provider,
clears both every two minutes:

- CAPRKE2 fails to build its etcd client and logs `Failed to move leadership to candidate
  machine` ([rancher/cluster-api-provider-rke2#919][caprke2-919], fixed from CAPRKE2 v0.26.0,
  newer than the release the pinned Turtles installs). The CronJob restarts
  `rke2-control-plane-controller-manager`, at most every five minutes.
- A machine stays `Deleting` at `WaitingForPreTerminateHook`: the Harvester load balancer checks
  only that port 6443 accepts connections, so it keeps the outgoing server after its etcd member
  is removed, and requests sent to it hang. After three minutes the CronJob stops that VM on
  Harvester (`runStrategy: Halted`), with the cluster's `harvester-identity` kubeconfig; CAPI
  deletes it afterwards. It first checks, through the cluster's `<cluster>-kubeconfig` and an etcd
  pod on another server, that the server has left etcd, and keeps the VM otherwise: a one-server
  control plane has two etcd members while its replacement joins, and stopping the outgoing
  server before CAPRKE2 removes its member leaves etcd without quorum. For that, its Role reads
  Secrets by name in the clusters' namespace. The pinned CAPHV release lists Harvester 1.7 and 1.8 as supported.

The pinned CAPHV release can mark a `HarvesterMachine` ready without the `status.initialization.provisioned`
field that CAPI's `v1beta2` contract reads. This happens when the VM's address appears only after
the VM starts, as with DHCP, and the Machine then never leaves `Provisioning`. CAPHV's main
branch fixes it, in no release yet. Until then `harvester-provider.yaml` carries a
`MutatingAdmissionPolicy` that sets the field whenever CAPHV writes `ready`; it needs Kubernetes
1.36 on the management cluster.

The EKS example uses `AWSManagedControlPlane` and `AWSManagedMachinePool` directly. Its
Kubernetes version is independent of the RKE2 examples.

## Providers without this repository's Ansible

Merge these files into the management cluster's existing Turtles releases. Do not install a
second `rancher-turtles` release.

| File | Purpose |
|---|---|
| [`platform/turtles-values.yaml`](platform/turtles-values.yaml) | `rancher-turtles` chart: core CAPI version and config Secret |
| [`platform/providers-values.yaml`](platform/providers-values.yaml) | `rancher-turtles-providers` chart: CAPA, CAPD and both CAPRKE2 providers |
| [`platform/core-config.yaml`](platform/core-config.yaml) | Secret enabling core CAPI's `ClusterTopology` feature |
| [`platform/k3s-providers.yaml`](platform/k3s-providers.yaml) | `CAPIProvider` resources for the k3s bootstrap and control plane providers; apply with `kubectl` |
| [`platform/harvester-provider.yaml`](platform/harvester-provider.yaml) | `CAPIProvider` for CAPHV; apply with `kubectl`, then create the `harvester-identity` Secret |

Use the charts from the Turtles tag in `turtles-values.yaml` or the matching Rancher-packaged
chart. Apply `core-config.yaml` in `cattle-capi-system` before the core provider reconciles.
CAPA needs its Secrets before it starts. The values keep RKE2 and CAPD in
`cattle-turtles-system` to match migrated installs; the Ansible deploy uses the chart's own
namespaces instead because Helm cannot adopt an existing namespace. `check-platform.py`
accepts both.

## Repository layout

```text
clusterclasses/   ClusterClasses and the AWS CCM ClusterResourceSets (Fleet bundles)
identities/       AWS cluster identity (Fleet bundle)
clusters/         example clusters (Fleet bundles)
harvester/        Harvester ClusterClass and example cluster (Fleet bundles, outside gitrepo.yaml)
platform/         provider chart values, the k3s and Harvester providers; applied by the platform, never by Fleet
scripts/          validate-repo.py, check-platform.py, sync-providers.py and schema helpers
tests/            unit tests for the scripts
docs/             migration guide
gitrepo.yaml      Fleet GitRepo for the three bundle directories
```

## Development

Requirements: [uv][uv], [yq][yq] v4.44.3 or newer and Helm v4 (CI renders the charts with the
versions in `.github/workflows/fleet-validate.yaml`). uv installs the Python and the packages
that `uv.lock` pins.

```bash
uv run --group fleet python scripts/validate-repo.py --schemas
uv run --group fleet python -m unittest discover -s tests
```

`validate-repo.py` checks YAML, Fleet dependencies, template references, patch paths, CIDRs
and version conventions. `--schemas` downloads the pinned CRDs, Kubernetes schemas and Turtles
charts, then validates every resource and renders both platform charts offline, which also
checks the values files against the charts' schemas. Static checks
do not cover CEL rules, admission defaults or a real bootstrap.

GitHub Actions runs three workflows:

- **Fleet manifests** checks the provider pins against the Turtles catalogue, then runs the
  schema validation and unit tests on every pull request and every push to `main`.
- **Fleet platform check** builds a disposable management cluster on the runner with this
  repository's Ansible, installs this branch's `providers-values.yaml` and runs
  `check-platform.py`. It then registers `gitrepo.yaml`, pointed at the commit under test and
  narrowed to the Docker classes and examples, waits for CAPI to provision
  `docker-rke2-example` and `docker-k3s-example`, for Turtles to import them into Rancher and
  for a pod to run on each, and deletes the clusters. It deploys the Ansible `rancher_version`, which the `platform/` pins
  follow.
  Its `platform` job is a required check: it runs when a pull request changes `platform/`,
  the Docker classes or examples, `gitrepo.yaml`, the check, the `capi_providers` role or the
  workflow, and is skipped
  (which passes) otherwise. CAPA gets dummy credentials, so it creates no AWS resources.
  The weekly run also fails if the pins drift from the Turtles catalogue.
- **Fleet provider sync** runs `sync-providers.py` on every pull request from this repository
  that changes `platform/*-values.yaml` or the Ansible `config.yml`, and commits any rewritten pins to the branch as
  `github-actions[bot]`. GitHub holds the workflow runs that this `GITHUB_TOKEN` push starts
  until someone with write access approves them; the job approves them, so the required checks
  run on the synced commit. The checks on the replaced commit fail on the drift. Pull requests
  from forks get no sync commit: run the script and push.

Renovate uses the shared [mbologna/.github preset][preset], so routine updates automerge on
green CI after its release-age gate. Renovate updates `rancher_version` only: Turtles, core
CAPI, CAPD, CAPA and CAPRKE2 are disabled there, and Provider sync adds them and the
`rancher-version` pin to the Rancher update PR. A Rancher update automerges once the required
`e2e` and `platform` checks have deployed the stack and provisioned the Docker example, minors
and majors too after their age gate (no manual reviews since 2026-12-10). The preset lists `github-actions[bot]` in
`gitIgnoredAuthors`, so the sync commit does not stop Renovate from rebasing the branch.
RKE2 and kind node image patches are grouped and automerge on the same `platform` check, which
provisions the Docker example on them. AWS CCM patches automerge on the `validate` check, which
only confirms that registry.k8s.io serves the pinned image: nothing exercises AWS. RKE2 minor upgrades are disabled because they need new classes and a CCM
migration.

[preset]: https://github.com/mbologna/.github/blob/main/renovate-config.json
[catalog]: https://github.com/rancher/turtles/blob/main/internal/controllers/clusterctl/config-prime.yaml
[uv]: https://docs.astral.sh/uv/
[yq]: https://github.com/mikefarah/yq
[k3s-provider]: https://github.com/k3s-io/cluster-api-k3s
[caphv]: https://github.com/harvester/cluster-api-provider-harvester
[harvester-matrix]: https://www.suse.com/suse-harvester/support-matrix/all-supported-versions/harvester-v1-9-x/
[caprke2-919]: https://github.com/rancher/cluster-api-provider-rke2/issues/919
