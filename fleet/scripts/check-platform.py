#!/usr/bin/env python3
"""Read-only deployment preflight. Requires an explicit management kubecontext."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Relative to the repository root, the parent of fleet/.
ANSIBLE_CONFIG = "ansible/group_vars/all/config.yml"
SUPPORT_MATRIX = "support-matrix.yaml"
# Fresh installs use the chart's namespaces: Helm cannot adopt the existing
# cattle-turtles-system that the values file keeps for migrated installs.
CHART_NAMESPACES = {
    ("bootstrap", "rke2"): "rke2-bootstrap-system",
    ("controlPlane", "rke2"): "rke2-control-plane-system",
    ("infrastructure", "aws"): "capa-system",
    ("infrastructure", "docker"): "capd-system",
}


def yaml_documents(path):
    result = subprocess.run(
        ["yq", "-o=json", "-I=0", ".", str(path)],
        text=True,
        capture_output=True,
        check=True,
    )
    return [json.loads(line) for line in result.stdout.splitlines() if line]


def prime_version(text):
    """rancher_prime_version from the Ansible config, as the image tag vX.Y.Z."""
    match = re.search(r"^rancher_prime_version: \"?(\d+\.\d+\.\d+)\"?$", text, re.MULTILINE)
    if not match:
        raise ValueError(f"{ANSIBLE_CONFIG}: expected a 'rancher_prime_version: \"X.Y.Z\"' pin")
    return f"v{match[1]}"


def bundled_turtles(setting):
    """Turtles release Rancher bundles, from its rancher-turtles-version Setting (110.0.4+up0.27.4)."""
    value = setting.get("value") or setting.get("default") or ""
    match = re.fullmatch(r"[^+]+\+up(\d+\.\d+\.\d+)", value)
    if not match:
        raise ValueError(f"Setting/rancher-turtles-version: unexpected value {value!r}")
    return f"v{match[1]}"


def kubernetes_range(matrix, rancher):
    """(min, max) management Kubernetes minors for a Rancher vX.Y.Z, from support-matrix.yaml."""
    line = ".".join(rancher.lstrip("v").split(".")[:2])
    row = matrix.get("rancher", {}).get(line)
    if not row:
        raise ValueError(f"{SUPPORT_MATRIX}: no row for Rancher {line}")
    return tuple(int(row["kubernetes"][key].split(".")[1]) for key in ("min", "max"))


def provider_errors(items, expected, chart_owned=True):
    errors = []
    for provider_type, name, namespace, version in expected:
        matches = [
            item
            for item in items
            if item.get("spec", {}).get("type") == provider_type
            and item.get("spec", {}).get("name", item["metadata"]["name"]) == name
        ]
        if len(matches) != 1:
            errors.append(f"{provider_type}/{name}: expected one owner, found {len(matches)}")
            continue
        provider = matches[0]
        release = "rancher-turtles" if provider_type == "core" else "rancher-turtles-providers"
        annotations = provider["metadata"].get("annotations", {})
        # Rancher-managed Turtles creates the core provider as a Helm hook, which has no release annotation.
        hook_owned = provider_type == "core" and "helm.sh/hook" in annotations
        if (
            chart_owned
            and annotations.get("meta.helm.sh/release-name") != release
            and not hook_owned
        ):
            errors.append(f"{provider_type}/{name}: expected platform Helm release {release}")
        if provider["metadata"]["namespace"] not in (
            namespace,
            CHART_NAMESPACES.get((provider_type, name)),
        ):
            errors.append(f"{provider_type}/{name}: expected namespace {namespace}")
        if provider["spec"].get("version") != version or provider["spec"].get(
            "enableAutomaticUpdate", False
        ):
            errors.append(
                f"{provider_type}/{name}: spec must pin {version} without automatic updates"
            )
        status = provider.get("status", {})
        if status.get("installedVersion") != version:
            errors.append(f"{provider_type}/{name}: installed version must be {version}")
        conditions = status.get("conditions", [])
        installed = any(
            item["type"] == "ProviderInstalled" and item["status"] == "True" for item in conditions
        )
        if status.get("phase") != "Ready" or not installed:
            errors.append(f"{provider_type}/{name}: ProviderInstalled is not True")
        # Turtles refreshes only the conditions it re-evaluates, so any one of them may lag a generation.
        generation = provider["metadata"].get("generation")
        if (
            conditions
            and max(item.get("observedGeneration", generation) for item in conditions) != generation
        ):
            errors.append(f"{provider_type}/{name}: provider status is stale")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True, help="Management kubecontext; no default")
    parser.add_argument(
        "--without",
        action="append",
        choices=("aws", "docker", "k3s"),
        default=[],
        help="Skip the checks of a provider the deploy left out; repeatable",
    )
    parser.add_argument(
        "--with",
        dest="with_providers",
        action="append",
        choices=("harvester",),
        default=[],
        help="Also check an opt-in provider; repeatable",
    )
    parser.add_argument(
        "--distribution",
        choices=("community", "prime"),
        default="community",
        help="prime: expect rancher_prime_version and the Turtles release Rancher bundles",
    )
    args = parser.parse_args()
    errors = []

    def kubectl(*arguments):
        result = subprocess.run(
            [
                "kubectl",
                "--context",
                args.context,
                "--request-timeout=30s",
                *arguments,
                "-o",
                "json",
            ],
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(result.stdout)

    values = yaml_documents(ROOT / "platform/providers-values.yaml")[0]["providers"]
    core = yaml_documents(ROOT / "platform/turtles-values.yaml")[0]["cluster-api-operator"][
        "cluster-api"
    ]["core"]
    expected = [("core", "cluster-api", core["namespace"], core["version"])]
    for key, provider_type, name in (
        ("bootstrapRKE2", "bootstrap", "rke2"),
        ("controlplaneRKE2", "controlPlane", "rke2"),
        ("infrastructureAWS", "infrastructure", "aws"),
        ("infrastructureDocker", "infrastructure", "docker"),
    ):
        if provider_type == "infrastructure" and name in args.without:
            continue
        expected.append((provider_type, name, values[key]["namespace"], values[key]["version"]))
    capiproviders = kubectl("get", "capiproviders.turtles-capi.cattle.io", "-A")["items"]
    errors.extend(provider_errors(capiproviders, expected))
    # The chart has no k3s providers; the Ansible role applies platform/k3s-providers.yaml.
    if "k3s" not in args.without:
        k3s = [
            (item["spec"]["type"], "k3s", item["metadata"]["namespace"], item["spec"]["version"])
            for item in yaml_documents(ROOT / "platform/k3s-providers.yaml")
            if item.get("kind") == "CAPIProvider"
        ]
        errors.extend(provider_errors(capiproviders, k3s, chart_owned=False))
    # CAPHV is opt-in; the Ansible role applies platform/harvester-provider.yaml.
    if "harvester" in args.with_providers:
        harvester = [
            (
                item["spec"]["type"],
                "harvester",
                item["metadata"]["namespace"],
                item["spec"]["version"],
            )
            for item in yaml_documents(ROOT / "platform/harvester-provider.yaml")
            if item.get("kind") == "CAPIProvider"
        ]
        errors.extend(provider_errors(capiproviders, harvester, chart_owned=False))
    # Community Rancher bundles the Turtles release that fleet/platform/ was synced against. Prime
    # has patch releases the community repository lacks, and no public build.yaml to read its
    # Turtles from, so expect the release that Rancher itself reports bundling.
    pins = (ROOT / "platform/turtles-values.yaml").read_text()
    if args.distribution == "prime":
        rancher = prime_version((ROOT.parent / ANSIBLE_CONFIG).read_text())
        turtles = bundled_turtles(
            kubectl("get", "settings.management.cattle.io", "rancher-turtles-version")
        )
    else:
        rancher = re.search(r"# rancher-version: (v\d+\.\d+\.\d+)", pins)[1]
        turtles = re.search(r"# chart-version: (v\d+\.\d+\.\d+)", pins)[1]
    matrix = next(
        document
        for document in yaml_documents(ROOT.parent / SUPPORT_MATRIX)
        if isinstance(document, dict) and "rancher" in document
    )
    low, high = kubernetes_range(matrix, rancher)
    server = kubectl("version")["serverVersion"]
    minor = int(re.match(r"\d+", server["minor"])[0])
    if server["major"] != "1" or not low <= minor <= high:
        errors.append(
            f"management Kubernetes must be 1.{low} to 1.{high} for Rancher {rancher},"
            f" not {server['major']}.{minor}"
        )
    # Registration tokens created while this is empty never get a manifest URL, so imports stall.
    if not kubectl("get", "settings.management.cattle.io", "server-url").get("value"):
        errors.append(
            "Rancher server-url is empty: set it (first UI login) before creating clusters"
        )
    deployments = kubectl("get", "deployments", "-A")["items"]
    controllers = [
        "capi-controller-manager",
        "rke2-bootstrap-controller-manager",
        "rke2-control-plane-controller-manager",
        "rancher-turtles-controller-manager",
        "rancher",
    ]
    controllers += [
        controller
        for name, controller in (
            ("aws", "capa-controller-manager"),
            ("docker", "capd-controller-manager"),
            ("k3s", "capi-k3s-bootstrap-controller-manager"),
            ("k3s", "capi-k3s-control-plane-controller-manager"),
        )
        if name not in args.without
    ]
    if "harvester" in args.with_providers:
        controllers.append("caphv-controller-manager")
    for name in controllers:
        matches = [item for item in deployments if item["metadata"]["name"] == name]
        if len(matches) != 1:
            errors.append(f"Deployment/{name}: expected one controller, found {len(matches)}")
            continue
        deployment = matches[0]
        if (
            deployment.get("status", {}).get("observedGeneration", 0)
            < deployment["metadata"]["generation"]
        ):
            errors.append(f"Deployment/{name}: status is stale")
        if deployment.get("status", {}).get("availableReplicas", 0) < 1:
            errors.append(f"Deployment/{name}: no available replicas")
        if name in ("rancher", "rancher-turtles-controller-manager"):
            version = rancher if name == "rancher" else turtles
            images = [
                item["image"].split("@")[0]
                for item in deployment["spec"]["template"]["spec"]["containers"]
            ]
            if not any(image.endswith(f":{version}") for image in images):
                errors.append(f"Deployment/{name}: expected image version {version}")
        if name == "capi-controller-manager":
            arguments = " ".join(
                arg
                for container in deployment["spec"]["template"]["spec"]["containers"]
                for arg in container.get("args", [])
            )
            if "ClusterTopology=true" not in arguments:
                errors.append("core CAPI must enable ClusterTopology")
            if "MachinePool=false" in arguments:
                errors.append("core CAPI must enable MachinePool")
        if name == "capa-controller-manager":
            arguments = " ".join(
                arg
                for container in deployment["spec"]["template"]["spec"]["containers"]
                for arg in container.get("args", [])
            )
            if "MachinePool=true" not in arguments or "EKS=false" in arguments:
                errors.append("CAPA must enable MachinePool and EKS")
    required = {
        "clusters.cluster.x-k8s.io",
        "clusterclasses.cluster.x-k8s.io",
        "machinepools.cluster.x-k8s.io",
        "clusterresourcesets.addons.cluster.x-k8s.io",
        "awsclustertemplates.infrastructure.cluster.x-k8s.io",
        "awsmachinetemplates.infrastructure.cluster.x-k8s.io",
        "awsclusterstaticidentities.infrastructure.cluster.x-k8s.io",
        "awsmanagedcontrolplanes.controlplane.cluster.x-k8s.io",
        "awsmanagedmachinepools.infrastructure.cluster.x-k8s.io",
        "rke2controlplanetemplates.controlplane.cluster.x-k8s.io",
        "rke2configtemplates.bootstrap.cluster.x-k8s.io",
        "dockermachinetemplates.infrastructure.cluster.x-k8s.io",
        "dockerclustertemplates.infrastructure.cluster.x-k8s.io",
        "kthreescontrolplanetemplates.controlplane.cluster.x-k8s.io",
        "kthreesconfigtemplates.bootstrap.cluster.x-k8s.io",
    }
    skipped = [{"k3s": "kthrees"}.get(name, name) for name in args.without]
    required = {crd for crd in required if not any(crd.startswith(name) for name in skipped)}
    for crd in kubectl("get", "crds")["items"]:
        if crd["metadata"]["name"] not in required:
            continue
        required.remove(crd["metadata"]["name"])
        if not any(
            version["name"] == "v1beta2" and version["served"]
            for version in crd["spec"]["versions"]
        ):
            errors.append(f"{crd['metadata']['name']}: v1beta2 must be served")
        if not any(
            item["type"] == "Established" and item["status"] == "True"
            for item in crd.get("status", {}).get("conditions", [])
        ):
            errors.append(f"{crd['metadata']['name']}: CRD is not Established")
    if required:
        errors.append(f"Missing CRDs: {', '.join(sorted(required))}")
    # CAPHV serves its templates as v1beta1 only.
    if "harvester" in args.with_providers:
        names = {crd["metadata"]["name"] for crd in kubectl("get", "crds")["items"]}
        for crd in (
            "harvesterclustertemplates.infrastructure.cluster.x-k8s.io",
            "harvestermachinetemplates.infrastructure.cluster.x-k8s.io",
        ):
            if crd not in names:
                errors.append(f"Missing CRD: {crd}")
        secret = kubectl("get", "secret", "harvester-identity", "-n", "default")
        if not secret.get("data", {}).get("kubeconfig"):
            errors.append("Secret/harvester-identity: missing the kubeconfig key")
    for name, keys in (
        ()
        if "aws" in args.without
        else (
            ("cluster-identity", {"AccessKeyID", "SecretAccessKey"}),
            ("capa-credentials", {"AWS_B64ENCODED_CREDENTIALS"}),
        )
    ):
        secret = kubectl("get", "secret", name, "-n", values["infrastructureAWS"]["namespace"])
        if not all(secret.get("data", {}).get(key) for key in keys):
            errors.append(f"Secret/{name}: missing required credential keys")
    local_names = {
        (item["metadata"].get("namespace", "default"), item["metadata"]["name"])
        for path in (ROOT / "clusters").glob("*/cluster.yaml")
        for item in yaml_documents(path)
        if item["kind"] == "Cluster"
    }
    for cluster in kubectl("get", "clusters.cluster.x-k8s.io", "-A")["items"]:
        key = (cluster["metadata"]["namespace"], cluster["metadata"]["name"])
        if key in local_names:
            errors.append(
                f"Cluster/{key[0]}/{key[1]} already exists: review migration; do not apply fresh-install defaults"
            )
    if errors:
        sys.exit("\n".join(f"ERROR: {error}" for error in errors))
    print("Platform providers, controllers, CRDs and fresh-install cluster names passed preflight.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"Preflight command failed: {error.cmd}\n{error.stderr or ''}")
    except (OSError, ValueError) as error:
        sys.exit(f"ERROR: {error}")
