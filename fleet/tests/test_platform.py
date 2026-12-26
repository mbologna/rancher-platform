"""Offline regression tests for platform preflight and schema translation."""

import copy
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from schema_validation import kubernetes_schema  # noqa: E402 (after the sys.path entry)

spec = importlib.util.spec_from_file_location("check_platform", ROOT / "scripts/check-platform.py")
platform = importlib.util.module_from_spec(spec)
spec.loader.exec_module(platform)


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.provider = {
            "metadata": {
                "name": "aws",
                "namespace": "capa-system",
                "generation": 2,
                "annotations": {"meta.helm.sh/release-name": "rancher-turtles-providers"},
            },
            "spec": {"name": "aws", "type": "infrastructure", "version": "v2.11.1"},
            "status": {
                "installedVersion": "v2.11.1",
                "phase": "Ready",
                "conditions": [
                    {"type": "ProviderInstalled", "status": "True", "observedGeneration": 2}
                ],
            },
        }
        self.expected = [("infrastructure", "aws", "capa-system", "v2.11.1")]

    def test_prime_expects_rancher_prime_version(self):
        config = 'rancher_version: "2.16.0"\nrancher_prime_version: "2.16.1"\n'
        self.assertEqual(platform.prime_version(config), "v2.16.1")
        with self.assertRaises(ValueError):
            platform.prime_version('rancher_prime_version: "{{ latest }}"\n')

    def test_prime_expects_the_turtles_rancher_bundles(self):
        self.assertEqual(platform.bundled_turtles({"value": "111.0.1+up0.28.1"}), "v0.28.1")
        # Unset, the setting reports Rancher's built-in default.
        self.assertEqual(
            platform.bundled_turtles({"value": "", "default": "111.0.0+up0.28.0"}), "v0.28.0"
        )
        with self.assertRaises(ValueError):
            platform.bundled_turtles({"value": ""})

    def test_kubernetes_range_follows_the_support_matrix(self):
        matrix = {"rancher": {"2.16": {"kubernetes": {"min": "1.35", "max": "1.37"}}}}
        self.assertEqual(platform.kubernetes_range(matrix, "v2.16.1"), (35, 37))
        with self.assertRaises(ValueError):
            platform.kubernetes_range(matrix, "v2.17.0")
        # The pinned community and Prime releases both have a row.
        documents = platform.yaml_documents(ROOT.parent / platform.SUPPORT_MATRIX)
        real = next(item for item in documents if isinstance(item, dict) and "rancher" in item)
        pins = (ROOT / "platform/turtles-values.yaml").read_text()
        community = re.search(r"# rancher-version: (v\S+)", pins)[1]
        prime = platform.prime_version((ROOT.parent / platform.ANSIBLE_CONFIG).read_text())
        for rancher in (community, prime):
            low, high = platform.kubernetes_range(real, rancher)
            self.assertLess(low, high)

    def test_ready_provider_passes(self):
        self.assertEqual(platform.provider_errors([self.provider], self.expected), [])

    def test_chart_default_namespace_passes(self):
        self.provider["metadata"]["namespace"] = "capd-system"
        self.provider["spec"]["name"] = "docker"
        expected = [("infrastructure", "docker", "cattle-turtles-system", "v2.11.1")]
        self.assertEqual(platform.provider_errors([self.provider], expected), [])

    def test_hook_owned_core_passes(self):
        self.provider["metadata"].update(
            namespace="cattle-capi-system", annotations={"helm.sh/hook": "post-install"}
        )
        self.provider["spec"].update(name="cluster-api", type="core")
        expected = [("core", "cluster-api", "cattle-capi-system", "v2.11.1")]
        self.assertEqual(platform.provider_errors([self.provider], expected), [])

    def test_duplicate_owners_fail(self):
        duplicate = copy.deepcopy(self.provider)
        duplicate["metadata"]["namespace"] = "another-namespace"
        self.assertIn(
            "found 2", platform.provider_errors([self.provider, duplicate], self.expected)[0]
        )

    def test_uninstalled_provider_fails(self):
        self.provider["status"]["conditions"][0]["status"] = "False"
        self.assertIn(
            "ProviderInstalled is not True",
            platform.provider_errors([self.provider], self.expected)[0],
        )

    def test_stale_status_fails(self):
        self.provider["status"]["conditions"][0]["observedGeneration"] = 1
        self.assertIn("stale", platform.provider_errors([self.provider], self.expected)[0])

    def test_one_lagging_condition_passes(self):
        self.provider["status"]["conditions"].append(
            {"type": "Ready", "status": "True", "observedGeneration": 1}
        )
        self.assertEqual(platform.provider_errors([self.provider], self.expected), [])

    def test_wrong_version_fails(self):
        self.provider["status"]["installedVersion"] = "v2.10.2"
        self.assertIn(
            "version must be", platform.provider_errors([self.provider], self.expected)[0]
        )

    def test_fleet_owned_provider_fails(self):
        self.provider["metadata"]["annotations"]["meta.helm.sh/release-name"] = "old-fleet-bundle"
        self.assertIn(
            "platform Helm release", platform.provider_errors([self.provider], self.expected)[0]
        )

    def test_schema_properties_are_not_schema_extensions(self):
        schema = kubernetes_schema(
            {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "x-kubernetes-int-or-string": {"type": "boolean"},
                },
            }
        )
        Draft7Validator(schema).validate({"type": "string", "x-kubernetes-int-or-string": False})

    def test_nullable_and_integer_or_string(self):
        Draft7Validator(kubernetes_schema({"type": "string", "nullable": True})).validate(None)
        schema = kubernetes_schema({"x-kubernetes-int-or-string": True})
        Draft7Validator(schema).validate("80")
        Draft7Validator(schema).validate(80)
        self.assertFalse(Draft7Validator(schema).is_valid([]))

    def test_unknown_fields_are_rejected_unless_preserved(self):
        schema = {"type": "object", "properties": {"known": {"type": "string"}}}
        self.assertFalse(Draft7Validator(kubernetes_schema(schema)).is_valid({"typo": "value"}))
        schema["x-kubernetes-preserve-unknown-fields"] = True
        self.assertTrue(Draft7Validator(kubernetes_schema(schema)).is_valid({"arbitrary": "value"}))

    def test_renovate_rules(self):
        config = json.loads((ROOT.parent / "renovate.json").read_text())
        self.assertEqual(config["extends"], ["github>mbologna/.github//renovate-config.json"])
        rules = config["packageRules"]
        groups = {rule["groupName"]: rule for rule in rules if "groupName" in rule}
        # RKE2 and kind patches automerge on the platform check, which provisions the Docker example
        # on them. AWS CCM patches automerge on validate, which checks the image is published; they
        # are split from minors, which stay off with majors, so a patch of the pinned line still shows.
        ccm = "registry.k8s.io/provider-aws/cloud-controller-manager"
        rke2 = groups["RKE2 and kind"]
        self.assertEqual(rke2["matchDepNames"], ["rancher/rke2", "k3s-io/k3s", "kindest/node"])
        self.assertTrue(rke2["automerge"])
        ccm_rules = [rule for rule in rules if rule.get("matchDepNames") == [ccm]]
        self.assertEqual(len(ccm_rules), 1)
        self.assertTrue(ccm_rules[0]["automerge"])
        self.assertTrue(
            any(
                rule.get("separateMinorPatch") is True
                and {"rancher/rke2", "kindest/node", ccm} <= set(rule["matchDepNames"])
                for rule in rules
            )
        )
        self.assertTrue(
            any(
                rule.get("enabled") is False
                and rule.get("matchUpdateTypes") == ["major", "minor"]
                and {"rancher/rke2", "kindest/node", ccm} <= set(rule.get("matchDepNames", []))
                for rule in rules
            )
        )
        # rancher_version is the one Rancher pin Renovate moves; nothing tracks the fleet/ copy, which
        # sync-providers.py derives. (rancher/rancher-ai-agent, another repository, may appear.)
        self.assertNotRegex(json.dumps(config), r"rancher/rancher(?![\w-])")
        # No manual reviews (2026-12-10): every update automerges after its age gate once the e2e and
        # platform checks pass, so no rule turns automerge off or asks for a person.
        for rule in rules:
            self.assertIsNot(rule.get("automerge"), False, rule.get("description"))
            self.assertNotIn("manual-review", rule.get("labels", []) + rule.get("addLabels", []))
        # The rest of the stack follows Rancher's Turtles catalogue.
        followers = {
            "rancher/turtles",
            "kubernetes-sigs/cluster-api",
            "kubernetes-sigs/cluster-api-provider-aws",
            "rancher/cluster-api-provider-rke2",
        }
        disabled = [
            rule
            for rule in rules
            if rule.get("enabled") is False
            and set(rule.get("matchDepNames", [])) == followers
            and not any(key.startswith("match") and key != "matchDepNames" for key in rule)
        ]
        self.assertEqual(len(disabled), 1)
        self.assertFalse(
            any(
                rule.get("enabled") is True and followers & set(rule.get("matchDepNames", []))
                for rule in rules[rules.index(disabled[0]) + 1 :]
            )
        )
        # Renovate ignores unstable versions by default; only check it is not switched off.
        self.assertIsNot(config.get("ignoreUnstable", True), False)
        self.assertIn("fleet/clusterclasses/aws-rke2/aws-ccm.yaml", config["ignorePaths"])

    def test_renovate_discovers_explicit_version_pins(self):
        config = json.loads((ROOT.parent / "renovate.json").read_text())
        matches = []
        for manager in config["customManagers"]:
            # Each manager reads only the files its managerFilePatterns name, as Renovate does.
            scopes = [re.compile(pattern.strip("/")) for pattern in manager["managerFilePatterns"]]
            for pattern in manager["matchStrings"]:
                expression = re.sub(r"\(\?<(\w+)>", r"(?P<\1>", pattern)
                for path in (
                    ROOT / "platform/turtles-values.yaml",
                    ROOT / "platform/providers-values.yaml",
                    ROOT / "clusters/aws-rke2-example/cluster.yaml",
                    ROOT / "clusters/docker-rke2-example/cluster.yaml",
                    ROOT / "clusterclasses/aws-rke2/aws-ccm-v136.yaml",
                    ROOT.parent / ".github/workflows/fleet-validate.yaml",
                ):
                    relative = path.relative_to(ROOT.parent).as_posix()
                    if not any(scope.search(relative) for scope in scopes):
                        continue
                    matches.extend(
                        {"depName": manager.get("depNameTemplate")} | match.groupdict()
                        for match in re.finditer(expression, path.read_text())
                    )
        dependencies = {match["depName"] for match in matches}
        self.assertTrue(
            {
                "rancher/turtles",
                "rancher/rke2",
                "kubernetes-sigs/cluster-api",
                "kubernetes-sigs/cluster-api-provider-aws",
                "rancher/cluster-api-provider-rke2",
                "kindest/node",
                "registry.k8s.io/provider-aws/cloud-controller-manager",
                "mikefarah/yq",
            }.issubset(dependencies)
        )
        rke2 = next(match for match in matches if match["depName"] == "rancher/rke2")
        self.assertIn("build", rke2["versioning"])


if __name__ == "__main__":
    unittest.main()
