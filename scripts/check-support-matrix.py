#!/usr/bin/env python3
"""Check the version pins against SUSE's support matrices in support-matrix.yaml.

Fails when a Rancher pin's minor is missing from the matrix or lacks the releases its
distribution needs, when a Kubernetes pin (RKE2, the kind node image, the fleet/ workload
clusters) falls outside the Kubernetes range of a pinned Rancher, or when Renovate's Kubernetes
cap lets it propose a minor beyond that range. With --harvester, also fails when the Harvester
minor does not pair with the pinned Rancher. A supported_os entry the matrix does not list is a
warning: rancher-platform tests its hosts itself (docs/hosts.md).
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
# The OS family the matrix validates another through.
OS_FAMILIES = {"opensuse-leap": "sles"}
PINS = {"community": "rancher_version", "prime": "rancher_prime_version"}
VERSION = re.compile(r"v?(\d+)\.(\d+)")


def minor(version):
    """'2.15.3' -> '2.15', 'v1.36.7+rke2r1' -> '1.36'."""
    match = VERSION.match(str(version))
    if not match:
        raise ValueError(f"not a version: {version}")
    return f"{match[1]}.{match[2]}"


def as_tuple(value):
    return tuple(int(part) for part in value.split("."))


def collect(root):
    """The pins the check reads, from the repository at root."""
    config = yaml.safe_load((root / "ansible/group_vars/all/config.yml").read_text())
    plays = yaml.safe_load((root / "ansible/main.yml").read_text())
    supported_os = next(
        (play["vars"]["supported_os"] for play in plays if "supported_os" in play.get("vars", {})),
        [],
    )
    kubernetes = {
        "rke2_version": config["rke2_version"],
        "kind_node_version": config["kind_node_version"],
    }
    for path in sorted(root.glob("fleet/clusters/*/cluster.yaml")):
        name = path.relative_to(root).as_posix()
        for document in yaml.safe_load_all(path.read_text()):
            if not isinstance(document, dict):
                continue
            spec = document.get("spec") or {}
            if document.get("kind") == "Cluster" and "topology" in spec:
                kubernetes[f"{name} topology.version"] = spec["topology"]["version"]
                for variable in spec["topology"].get("variables", []):
                    image = re.fullmatch(r"kindest/node:(v\S+)", str(variable.get("value")))
                    if image:
                        kubernetes[f"{name} {variable['name']}"] = image[1]
            # The EKS example's version is a REPLACE_WITH_* placeholder until filled in.
            if document.get("kind") == "AWSManagedControlPlane" and VERSION.match(
                str(spec.get("version"))
            ):
                kubernetes[f"{name} AWSManagedControlPlane"] = spec["version"]
    renovate = json.loads((root / "renovate.json").read_text())
    caps = [
        rule["allowedVersions"]
        for rule in renovate.get("packageRules", [])
        if "rancher/rke2" in rule.get("matchDepNames", []) and "allowedVersions" in rule
    ]
    return {
        "rancher": {distribution: config[pin] for distribution, pin in PINS.items()},
        "kubernetes": kubernetes,
        "renovate_caps": caps,
        "supported_os": supported_os,
    }


def highest_allowed_minor(allowed_versions):
    """The highest Kubernetes 1.x minor a Renovate /regex/ allowedVersions accepts."""
    pattern = re.compile(allowed_versions.strip("/"))
    allowed = [number for number in range(20, 100) if pattern.search(f"v1.{number}.0")]
    return f"1.{max(allowed)}" if allowed else None


def check(matrix, pins, distributions=("community", "prime"), harvester=None):
    """Return (errors, warnings) for the pins against the matrix."""
    errors, warnings = [], []
    lines = {}
    for distribution in distributions:
        pin, version = PINS[distribution], pins["rancher"][distribution]
        line = minor(version)
        row = matrix.get("rancher", {}).get(line)
        if row is None:
            errors.append(f"{pin} {version}: Rancher {line} is not in support-matrix.yaml")
        elif not row.get(distribution):
            errors.append(f"{pin} {version}: Rancher {line} has no {distribution} releases")
        else:
            lines[line] = row
    for name, version in pins["kubernetes"].items():
        kubernetes = minor(version)
        for line, row in sorted(lines.items()):
            low, high = row["kubernetes"]["min"], row["kubernetes"]["max"]
            if not as_tuple(low) <= as_tuple(kubernetes) <= as_tuple(high):
                errors.append(
                    f"{name} {version}: Rancher {line} supports Kubernetes {low} to {high}"
                )
    if lines:
        ceiling = min((row["kubernetes"]["max"] for row in lines.values()), key=as_tuple)
        for cap in pins["renovate_caps"]:
            highest = highest_allowed_minor(cap)
            if highest and as_tuple(highest) > as_tuple(ceiling):
                errors.append(
                    f"renovate.json allowedVersions {cap} lets Renovate propose Kubernetes "
                    f"{highest}, beyond {ceiling}"
                )
    for entry in pins["supported_os"]:
        family, _, version = entry.partition(" ")
        for line, row in sorted(lines.items()):
            if version not in row.get("os", {}).get(OS_FAMILIES.get(family, family), []):
                warnings.append(f"supported_os {entry}: not in the Rancher {line} matrix")
    if harvester:
        line = minor(harvester)
        row = matrix.get("harvester", {}).get(line)
        if row is None:
            errors.append(f"Harvester {harvester}: Harvester {line} is not in support-matrix.yaml")
        else:
            for rancher_line in sorted(lines):
                if rancher_line not in row["rancher"]:
                    errors.append(
                        f"Harvester {harvester}: pairs with Rancher {', '.join(row['rancher'])}, "
                        f"not {rancher_line}"
                    )
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository to check")
    parser.add_argument("--matrix", type=Path, help="Default: support-matrix.yaml in --root")
    parser.add_argument(
        "--distribution",
        choices=("community", "prime", "both"),
        default="both",
        help="Rancher pins to check (default both)",
    )
    parser.add_argument("--harvester", help="Harvester version to pair with the Rancher pins")
    args = parser.parse_args()
    matrix = yaml.safe_load((args.matrix or args.root / "support-matrix.yaml").read_text())
    distributions = ("community", "prime") if args.distribution == "both" else (args.distribution,)
    errors, warnings = check(matrix, collect(args.root), distributions, args.harvester)
    for warning in warnings:
        print(f"WARNING: {warning}")
    if errors:
        sys.exit("\n".join(f"ERROR: {error}" for error in errors))
    print("The pins are inside SUSE's support matrices in support-matrix.yaml.")


if __name__ == "__main__":
    main()
