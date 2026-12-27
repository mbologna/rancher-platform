# Multi-node management cluster

rancher-platform can run the Rancher cluster on several hosts instead of one: three RKE2 servers
give Rancher its high-availability layout, and agents add capacity. List the hosts in the
inventory:

```yaml
servers:
  hosts:
    node1: {ansible_host: 10.0.0.11}
    node2: {ansible_host: 10.0.0.12}
    node3: {ansible_host: 10.0.0.13}
agents:            # optional
  hosts:
    node4: {ansible_host: 10.0.0.14}
```

and, optionally, set a free address for a virtual IP in
[`config.yml`](../ansible/group_vars/all/config.yml) (`rancher_vip: 10.0.0.10`) or with
`-e rancher_vip=10.0.0.10`. Ansible ranks group variables of the inventory file below `config.yml`,
so `rancher_vip` under `servers: vars:` in the inventory has no effect.

A single host in `servers` and no `agents` group is the default layout and behaves as before.

## How it deploys

- The first host in `servers` bootstraps RKE2. The other servers and the agents join it, one node at
  a time, servers first, so etcd keeps its quorum while nodes install or upgrade. They read the
  cluster token from the first server, unless `rke2_token` is set.
- Everything that talks to Kubernetes (cert-manager, Rancher, Rancher AI, the Helm charts, Fleet,
  Cluster API, the downstream clusters, the kubeconfig) runs once, on the first server.
- Rancher runs one replica per server, up to three. Traefik runs on every node.
- Docker, and with it kind, CAPD and the image cache, runs on the first server only. Every node
  pulls through the cache when it is on. Only the first server reaches CAPD's `kind` network, where
  a CAPD cluster's API server answers, so with CAPD on (`capd_enabled`) `deploy` pins the
  controllers that call it to the first server: core CAPI, CAPD, the RKE2 and k3s bootstrap and
  control plane providers, and the Turtles controller
  ([#188](https://github.com/mbologna/rancher-platform/issues/188)). Rancher recreates the core
  provider when it upgrades Turtles; the next `deploy` pins it again.

## The virtual IP

With `rancher_vip` set, [kube-vip](https://kube-vip.io/) runs on the servers and holds that address
(ARP, with leader election): the Kubernetes API (6443), RKE2's join port (9345) and the ingress
(80, 443) answer on it, whichever server is up. Nodes join through it, the API certificate lists
it, and `rancher_hostname` defaults to `rancher.<vip>.sslip.io`. The address must be free and in
the servers' subnet; `rancher_vip_interface` defaults to the first server's interface for its
default route.

Without a VIP, nodes join the first server, and `rancher_hostname` must resolve to the servers
(DNS round robin, or a load balancer of your own). The default, the first server's name, works but
fails over to nothing.

## Snapshots, restore and upgrades

- `./manage.sh snapshot` and `snapshots` run on the first server. Each server keeps its own local
  snapshots; configure S3 (`rke2_etcd_s3_bucket`) so a restore does not depend on one host's disk.
- `./manage.sh restore <name>` follows RKE2's multi-node procedure: it stops RKE2 and its
  containers on every server, restores the snapshot on the first, starts it, removes the old
  database on the others and starts them one at a time. The snapshot must be on the first server
  or in S3.
- Upgrades (a new `rke2_version` or `rancher_version`) roll through the nodes one at a time; the
  pre-upgrade snapshot is taken on the first server.

## Tested

Tested on 17 December 2026 on three bare-metal SLES 16.1 hosts as servers, with `rancher_vip` set:

- `deploy` brought up RKE2 v1.36 on all three, kube-vip holding the VIP and Rancher with three
  replicas; a second `deploy` reported no changes.
- Rebooting the server that held the VIP moved it to another server within seconds: Rancher missed
  about 6 seconds of requests on the VIP, and the server rejoined after it booted.
- `snapshot`, then `restore` about 4 minutes long: the cluster came back with the snapshot's state
  and all three servers Ready.

The same day, three SUSE Linux Micro 6.2 VMs with a VIP: a single-server cluster grew to three
servers on the next `deploy`, with SELinux enforcing, RKE2's processes confined
(`container_runtime_t`, no denials) and Rancher with three replicas.

Agents, an RKE2 or Rancher upgrade rolling through several nodes, and the pinned CAPD
controllers have not been tested.

**Settings:** [Multi-node](configuration.md#multi-node).
