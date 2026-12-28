from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fuse.models import FactoryConfig
from fuse.simulator import simulate
from fuse.verification import verify_schedule


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIO = {
    "machines": [{"id": "M1", "power_kw": 4}],
    "jobs": [
        {
            "id": "A",
            "due_time": 10,
            "operations": [
                {"id": "cut", "family": "aluminium", "setup_time": 2, "processing_times": {"M1": 5}}
            ],
        },
        {
            "id": "B",
            "due_time": 5,
            "operations": [
                {"id": "cut", "family": "steel", "setup_time": 1, "processing_times": {"M1": 2}}
            ],
        },
    ],
}


class ScheduleVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = FactoryConfig.from_dict(SCENARIO)
        self.result = simulate(self.config, "spt")

    def test_simulator_result_passes_independent_verification(self) -> None:
        report = verify_schedule(self.config, self.result)
        self.assertTrue(report["valid"], report["violations"])
        self.assertEqual(report["checks"]["expected_operations"], 2)

    def test_duration_tampering_is_detected(self) -> None:
        tampered = copy.deepcopy(self.result)
        tampered["operations"][0]["end_time"] += 1
        report = verify_schedule(self.config, tampered)
        self.assertFalse(report["valid"])
        self.assertIn("duration_mismatch", {row["code"] for row in report["violations"]})

    def test_missing_operation_is_detected(self) -> None:
        tampered = copy.deepcopy(self.result)
        tampered["operations"].pop()
        report = verify_schedule(self.config, tampered)
        self.assertFalse(report["valid"])
        self.assertIn("missing_operation", {row["code"] for row in report["violations"]})

    def test_invalid_machine_overlap_is_detected(self) -> None:
        scenario = {
            "machines": [{"id": "M1"}],
            "jobs": [
                {"id": "A", "operations": [{"id": "a", "processing_times": {"M1": 2}}]},
                {"id": "B", "operations": [{"id": "b", "processing_times": {"M1": 3}}]},
            ],
        }
        config = FactoryConfig.from_dict(scenario)
        result = simulate(config, "fifo")
        tampered = copy.deepcopy(result)
        tampered["operations"][1]["start_time"] = tampered["operations"][0]["start_time"]
        report = verify_schedule(config, tampered)
        self.assertIn("machine_overlap", {row["code"] for row in report["violations"]})

    def test_verification_cli_returns_success_for_valid_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "scenario.json"
            result_path = Path(directory) / "result.json"
            config_path.write_text(json.dumps(SCENARIO), encoding="utf-8")
            result_path.write_text(json.dumps(self.result), encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable, "-m", "fuse", "verify",
                    "--config", str(config_path), "--result", str(result_path),
                ],
                cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(json.loads(completed.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
