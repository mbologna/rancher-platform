import copy
import importlib.util
import unittest
from pathlib import Path

import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "check-support-matrix.py"
spec = importlib.util.spec_from_file_location("check_support_matrix", SCRIPT)
matrix_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix_check)

MATRIX = {
    "rancher": {
        "2.15": {
            "kubernetes": {"min": "1.34", "max": "1.36"},
            "community": True,
            "prime": True,
            "os": {"sles": ["16.0"], "sl-micro": ["6.2"]},
        },
        "2.16": {
            "kubernetes": {"min": "1.35", "max": "1.37"},
            "community": True,
            "prime": True,
            "os": {"sles": ["16.1", "16.0"], "sl-micro": ["6.2"]},
        },
        "2.17": {
            "kubernetes": {"min": "1.36", "max": "1.38"},
            "community": True,
            "prime": False,
            "os": {"sles": ["16.1"]},
        },
    },
    "harvester": {"1.9": {"rancher": ["2.15"]}, "1.10": {"rancher": ["2.16"]}},
}
PINS = {
    "rancher": {"community": "2.15.3", "prime": "2.15.5"},
    "kubernetes": {"rke2_version": "v1.36.7+rke2r1", "kind_node_version": "v1.36.4"},
    "renovate_caps": ["/^v1\\.(2[0-9]|3[0-6])(\\.|$)/"],
    "supported_os": ["sles 16.0", "sl-micro 6.2"],
}


def pins(**changes):
    result = copy.deepcopy(PINS)
    for key, value in changes.items():
        result[key] = value
    return result


class CheckTests(unittest.TestCase):
    def test_compatible_pins_pass(self):
        self.assertEqual(matrix_check.check(MATRIX, PINS), ([], []))

    def test_rancher_minor_update_with_supported_kubernetes_passes(self):
        # A Renovate pull request moving both Rancher pins to 2.16 while RKE2 stays on 1.36.
        errors, _ = matrix_check.check(
            MATRIX, pins(rancher={"community": "2.16.0", "prime": "2.16.1"})
        )
        self.assertEqual(errors, [])

    def test_rancher_outside_the_matrix_fails(self):
        errors, _ = matrix_check.check(
            MATRIX, pins(rancher={"community": "2.18.0", "prime": "2.15.5"})
        )
        self.assertEqual(
            errors, ["rancher_version 2.18.0: Rancher 2.18 is not in support-matrix.yaml"]
        )

    def test_rancher_update_that_drops_a_pinned_kubernetes_fails(self):
        changed = pins(
            rancher={"community": "2.16.0", "prime": "2.16.1"},
            kubernetes={"rke2_version": "v1.36.7+rke2r1", "kind_node_version": "v1.34.3"},
        )
        errors, _ = matrix_check.check(MATRIX, changed)
        self.assertEqual(
            errors, ["kind_node_version v1.34.3: Rancher 2.16 supports Kubernetes 1.35 to 1.37"]
        )

    def test_kubernetes_beyond_rancher_fails(self):
        changed = pins(
            kubernetes={"rke2_version": "v1.37.1+rke2r1", "kind_node_version": "v1.36.4"},
        )
        errors, _ = matrix_check.check(MATRIX, changed)
        self.assertEqual(
            errors, ["rke2_version v1.37.1+rke2r1: Rancher 2.15 supports Kubernetes 1.34 to 1.36"]
        )

    def test_prime_pin_on_a_line_without_prime_fails(self):
        errors, _ = matrix_check.check(
            MATRIX,
            pins(
                rancher={"community": "2.15.3", "prime": "2.17.0"},
                kubernetes={"rke2_version": "v1.36.7+rke2r1"},
            ),
        )
        self.assertEqual(
            errors, ["rancher_prime_version 2.17.0: Rancher 2.17 has no prime releases"]
        )

    def test_distribution_limits_the_pins_checked(self):
        changed = pins(rancher={"community": "2.18.0", "prime": "2.15.5"})
        self.assertEqual(matrix_check.check(MATRIX, changed, ("prime",)), ([], []))

    def test_renovate_cap_beyond_the_range_fails(self):
        errors, _ = matrix_check.check(
            MATRIX, pins(renovate_caps=["/^v1\\.(2[0-9]|3[0-7])(\\.|$)/"])
        )
        self.assertEqual(len(errors), 1)
        self.assertIn("lets Renovate propose Kubernetes 1.37, beyond 1.36", errors[0])

    def test_os_outside_the_matrix_warns(self):
        errors, warnings = matrix_check.check(
            MATRIX, pins(supported_os=["opensuse-leap 16.0", "sles 16.1"])
        )
        self.assertEqual(errors, [])
        self.assertEqual(warnings, ["supported_os sles 16.1: not in the Rancher 2.15 matrix"])

    def test_harvester_pairing(self):
        self.assertEqual(matrix_check.check(MATRIX, PINS, harvester="v1.9.1")[0], [])
        errors, _ = matrix_check.check(MATRIX, PINS, harvester="v1.10.0")
        self.assertEqual(errors, ["Harvester v1.10.0: pairs with Rancher 2.16, not 2.15"])
        errors, _ = matrix_check.check(MATRIX, PINS, harvester="v1.11.0")
        self.assertEqual(
            errors, ["Harvester v1.11.0: Harvester 1.11 is not in support-matrix.yaml"]
        )


class RepositoryTests(unittest.TestCase):
    def test_repository_pins_are_inside_the_matrix(self):
        root = SCRIPT.parents[1]
        matrix = yaml.safe_load((root / "support-matrix.yaml").read_text())
        errors, _ = matrix_check.check(matrix, matrix_check.collect(root))
        self.assertEqual(errors, [])

    def test_collect_reads_every_kubernetes_pin(self):
        collected = matrix_check.collect(SCRIPT.parents[1])
        names = set(collected["kubernetes"])
        self.assertIn("rke2_version", names)
        self.assertIn("kind_node_version", names)
        self.assertIn("fleet/clusters/docker-k3s-example/cluster.yaml topology.version", names)
        self.assertIn("fleet/clusters/docker-rke2-example/cluster.yaml dockerImage", names)
        self.assertEqual(len(collected["renovate_caps"]), 1)


if __name__ == "__main__":
    unittest.main()
