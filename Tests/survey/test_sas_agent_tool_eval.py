#!/usr/bin/env python3
"""Native local agent tool evaluation and benchmark regression canaries."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api import sas_agent_tool_eval as tool_eval


class ToolEvaluationTests(unittest.TestCase):
    def test_all_domain_adapters_have_grounded_coverage_and_negative_boundaries(self):
        result = tool_eval.evaluate()
        self.assertEqual(result["tests"]["passed"], result["tests"]["total"], result["gates"])
        self.assertGreater(result["tests"]["total"], 12)
        self.assertFalse(result["mutation_authority"])
        self.assertFalse(result["physical_bluetooth_audio_verified"])
        all_catalog = next(x for x in result["gates"] if x["gate"] == "all_catalog_is_complete")
        self.assertTrue(all_catalog["passed"])
        self.assertEqual(all_catalog["observed"]["missing"], [])

    def test_percentile_uses_actual_observations(self):
        self.assertEqual(tool_eval.percentile([1, 4, 8, 2], 50), 2)
        self.assertEqual(tool_eval.percentile([1, 4, 8, 2], 95), 8)
        self.assertEqual(tool_eval.percentile([3.4], 99), 3.4)
        with self.assertRaises(tool_eval.EvaluationError):
            tool_eval.percentile([], 95)

    def test_benchmark_has_three_distinct_real_python_cases_and_denominators(self):
        report = tool_eval.benchmark(3)
        self.assertEqual(report["operations_executed"], 9)
        self.assertEqual(set(report["measurements"]),
                         {"discover_all", "discover_bluetooth", "describe_exact"})
        for row in report["measurements"].values():
            self.assertEqual(row["n"], 3)
            self.assertEqual(row["passed"], 3)
            self.assertEqual(row["failed"], 0)
            self.assertGreaterEqual(row["latency_ms"]["p95"], row["latency_ms"]["p50"])
            self.assertGreaterEqual(row["latency_ms"]["p99"], row["latency_ms"]["p95"])
        self.assertFalse(report["performance_target_inferred"])
        self.assertFalse(report["physical_audio_proven"])

    def test_source_readiness_never_claims_host_windows_approval(self):
        report = tool_eval.readiness()
        self.assertEqual(report["kind"], "READ_ONLY_LOCAL_READINESS")
        self.assertTrue(report["registered_native_mcp_server_source"])
        self.assertTrue(all(x == "PROJECT_CONFIG_PRESENT" for x in report["project_clients"].values()))
        self.assertTrue(all(x == "SOURCE_PRESENT" for x in report["front_doors"].values()))
        self.assertFalse(report["windows_execution_admitted"])
        self.assertFalse(report["hardware_discovered"])
        self.assertFalse(report["user_service_authenticated"])
        self.assertFalse(report["physical_audio_proven"])

    def test_invalid_input_blocks_without_a_green_result(self):
        for count in (0, -1, 51, True):
            with self.subTest(count=count):
                with self.assertRaises(tool_eval.EvaluationError):
                    tool_eval.benchmark(count)
        result = subprocess.run([sys.executable, "-m", "harness.api.sas_agent_tool_eval",
                                 "benchmark", "--iterations", "0"], cwd=ROOT,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "HOLD")
        self.assertNotIn("Traceback", result.stderr)

    def test_real_cli_and_mcp_evaluation_tools_agree_on_counts(self):
        direct = subprocess.run([sys.executable, "-m", "harness.api.sas_agent_tool_eval",
                                 "evaluate"], cwd=ROOT, text=True,
                                capture_output=True, timeout=25)
        self.assertEqual(direct.returncode, 0, direct.stdout + direct.stderr)
        expected = json.loads(direct.stdout)
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "sas_tools_evaluate", "arguments": {}}}
        rpc = subprocess.run([sys.executable, "-m", "harness.mcp.sas_agent_tools_server"],
                             cwd=ROOT, input=json.dumps(message)+"\n", text=True,
                             capture_output=True, timeout=25)
        self.assertEqual(rpc.returncode, 0, rpc.stderr)
        payload = json.loads(rpc.stdout)["result"]
        self.assertFalse(payload["isError"], payload)
        observed = json.loads(payload["content"][0]["text"])
        self.assertEqual(observed["tests"], expected["tests"])


if __name__ == "__main__":
    unittest.main()
