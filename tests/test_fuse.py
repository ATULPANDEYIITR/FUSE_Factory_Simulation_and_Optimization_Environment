from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fuse.models import ConfigurationError, FactoryConfig
from fuse.optimizer import optimize, pareto_frontier
from fuse.simulator import simulate


def one_machine_config() -> FactoryConfig:
    return FactoryConfig.from_dict(
        {
            "machines": [{"id": "M1", "name": "Cutting", "power_kw": 4}],
            "jobs": [
                {
                    "id": "A", "release_time": 0, "due_time": 10, "weight": 1,
                    "operations": [{"id": "cut", "processing_times": {"M1": 5}, "family": "A", "setup_time": 2}],
                },
                {
                    "id": "B", "release_time": 0, "due_time": 5, "weight": 2,
                    "operations": [{"id": "cut", "processing_times": {"M1": 2}, "family": "B", "setup_time": 1}],
                },
            ],
            "energy_price_per_kwh": 0.2,
        }
    )


class ConfigurationTests(unittest.TestCase):
    def test_rejects_duplicate_machine_ids(self) -> None:
        raw = {
            "machines": [{"id": "M1"}, {"id": "M1"}],
            "jobs": [{"id": "J1", "operations": [{"processing_times": {"M1": 1}}]}],
        }
        with self.assertRaisesRegex(ConfigurationError, "Duplicate machine"):
            FactoryConfig.from_dict(raw)

    def test_rejects_unknown_machine_reference(self) -> None:
        raw = {
            "machines": [{"id": "M1"}],
            "jobs": [{"id": "J1", "operations": [{"processing_times": {"M9": 2}}]}],
        }
        with self.assertRaisesRegex(ConfigurationError, "unknown machine"):
            FactoryConfig.from_dict(raw)

    def test_rejects_non_positive_processing_time(self) -> None:
        raw = {
            "machines": [{"id": "M1"}],
            "jobs": [{"id": "J1", "operations": [{"processing_times": {"M1": 0}}]}],
        }
        with self.assertRaisesRegex(ConfigurationError, "greater than 0"):
            FactoryConfig.from_dict(raw)

    def test_rejects_unknown_fields_to_catch_typos(self) -> None:
        raw = {
            "machines": [{"id": "M1"}],
            "jobs": [{"id": "J1", "release": 3, "operations": [{"processing_times": {"M1": 1}}]}],
        }
        with self.assertRaisesRegex(ConfigurationError, "unsupported field"):
            FactoryConfig.from_dict(raw)


class SimulationTests(unittest.TestCase):
    def test_spt_dispatch_and_setup_time(self) -> None:
        result = simulate(one_machine_config(), "spt")
        self.assertEqual([row["job_id"] for row in result["operations"]], ["B", "A"])
        self.assertEqual(result["summary"]["makespan"], 9.0)
        self.assertEqual(result["summary"]["total_setup_time"], 2.0)
        self.assertEqual(result["summary"]["energy_kwh"], 36.0)
        self.assertEqual(result["summary"]["energy_cost"], 7.2)

    def test_first_operation_has_no_initial_setup(self) -> None:
        result = simulate(one_machine_config(), "fifo")
        self.assertEqual(result["operations"][0]["setup_time"], 0.0)
        self.assertEqual(result["summary"]["total_setup_time"], 1.0)

    def test_release_time_is_respected(self) -> None:
        config = FactoryConfig.from_dict(
            {
                "machines": [{"id": "M1"}],
                "jobs": [{"id": "J1", "release_time": 4, "operations": [{"processing_times": {"M1": 2}}]}],
            }
        )
        result = simulate(config, "fifo")
        self.assertEqual(result["operations"][0]["start_time"], 4.0)
        self.assertEqual(result["summary"]["makespan"], 6.0)

    def test_job_operations_obey_precedence(self) -> None:
        config = FactoryConfig.from_dict(
            {
                "machines": [{"id": "M1"}, {"id": "M2"}],
                "jobs": [
                    {
                        "id": "J1",
                        "operations": [
                            {"id": "first", "processing_times": {"M1": 2}},
                            {"id": "second", "processing_times": {"M2": 3}},
                        ],
                    }
                ],
            }
        )
        operations = simulate(config)["operations"]
        self.assertEqual([row["operation_id"] for row in operations], ["first", "second"])
        self.assertGreaterEqual(operations[1]["start_time"], operations[0]["end_time"])

    def test_two_machines_can_work_in_parallel(self) -> None:
        config = FactoryConfig.from_dict(
            {
                "machines": [{"id": "M1"}, {"id": "M2"}],
                "jobs": [
                    {"id": "A", "operations": [{"processing_times": {"M1": 3}}]},
                    {"id": "B", "operations": [{"processing_times": {"M2": 4}}]},
                ],
            }
        )
        result = simulate(config)
        self.assertEqual(result["summary"]["makespan"], 4.0)
        self.assertEqual(result["summary"]["system_utilization"], 0.875)

    def test_machine_available_from_is_honored(self) -> None:
        config = FactoryConfig.from_dict(
            {
                "machines": [{"id": "M1", "available_from": 5}],
                "jobs": [{"id": "J1", "operations": [{"processing_times": {"M1": 1}}]}],
            }
        )
        self.assertEqual(simulate(config)["summary"]["makespan"], 6.0)

    def test_unknown_policy_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown dispatch policy"):
            simulate(one_machine_config(), "random")


class OptimizationTests(unittest.TestCase):
    def test_optimizer_returns_minimum_objective_candidate(self) -> None:
        report = optimize(one_machine_config(), "makespan")
        values = [row["objective_value"] for row in report["candidates"]]
        self.assertEqual(report["best_result"]["summary"]["makespan"], min(values))
        self.assertEqual(len(report["candidates"]), 4)

    def test_optimizer_validates_objective_and_candidates(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown objective"):
            optimize(one_machine_config(), "profit")
        with self.assertRaisesRegex(ValueError, "At least one"):
            optimize(one_machine_config(), policies=[])


class ParetoTests(unittest.TestCase):
    def test_frontier_is_deterministic_and_contains_non_dominated_rules(self) -> None:
        report = pareto_frontier(one_machine_config())
        self.assertEqual(report["candidate_count"], 4)
        self.assertGreaterEqual(report["frontier_count"], 1)
        self.assertEqual(report["frontier_count"], len(report["frontier"]))
        self.assertEqual(report["direction"], "minimize")
        for candidate in report["frontier"]:
            self.assertNotIn("dominated_by", candidate)
            self.assertEqual(set(candidate["metrics"]), {"makespan", "weighted_tardiness", "energy_cost"})

    def test_frontier_validates_objectives_and_policies(self) -> None:
        with self.assertRaisesRegex(ValueError, "At least one Pareto objective"):
            pareto_frontier(one_machine_config(), objectives=[])
        with self.assertRaisesRegex(ValueError, "Unknown Pareto objective"):
            pareto_frontier(one_machine_config(), objectives=["profit"])
        with self.assertRaisesRegex(ValueError, "Unsupported dispatch policy"):
            pareto_frontier(one_machine_config(), policies=["random"])


class CliTests(unittest.TestCase):
    def test_validate_command_and_atomic_output(self) -> None:
        sample = {
            "machines": [{"id": "M1"}],
            "jobs": [{"id": "J1", "operations": [{"processing_times": {"M1": 1}}]}],
        }
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "scenario.json"
            output_path = Path(directory) / "nested" / "report.json"
            config_path.write_text(json.dumps(sample), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-m", "fuse", "validate", "--config", str(config_path), "--output", str(output_path)],
                cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            report = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(report["valid"])
            self.assertEqual(report["operations"], 1)

    def test_invalid_configuration_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "bad.json"
            config_path.write_text("{}", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-m", "fuse", "validate", "--config", str(config_path)],
                cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("FUSE error:", completed.stderr)


    def test_pareto_command_returns_tradeoff_report(self) -> None:
        sample = {
            "machines": [{"id": "M1"}],
            "jobs": [{"id": "J1", "operations": [{"processing_times": {"M1": 1}}]}],
        }
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "scenario.json"
            config_path.write_text(json.dumps(sample), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-m", "fuse", "pareto", "--config", str(config_path)],
                cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            report = json.loads(completed.stdout)
            self.assertEqual(report["candidate_count"], 4)
            self.assertGreaterEqual(report["frontier_count"], 1)

if __name__ == "__main__":
    unittest.main()
