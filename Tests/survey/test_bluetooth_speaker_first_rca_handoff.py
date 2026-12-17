"""Regression guards for the Dec 14 speaker-first Windows RCA successor.
Only synthetic/source checks. Never touches host Bluetooth or private evidence.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "harness/api/bluetooth-speaker-first-rca-20261214.v1.json"
HANDOFF = ROOT / "docs/handoff/bluetooth-speaker-first-rca-20261214.md"
ROUTE = ROOT / "harness/api/bluetooth-peripheral-incident-route.v1.json"


def load():
    return json.loads(SPEC.read_text(encoding="utf-8"))


class SpeakerFirstRcaHandoffTests(unittest.TestCase):
    def test_exact_canonical_owner_and_linkage(self):
        spec = load()
        canonical = json.loads(ROUTE.read_text(encoding="utf-8"))
        self.assertEqual(spec["schema"], "sas.bluetooth.speaker-first-rca-handoff/v1")
        self.assertEqual(spec["owner"], "SysAdminSuite")
        self.assertEqual(spec["parent_issue"], 580)
        self.assertEqual(canonical["entrypoint"], "Recover-BluetoothPeripheral.cmd")
        self.assertEqual(canonical["api_entrypoint"], "SasBluetooth.cmd")
        self.assertEqual(set(spec["dependent_issues"]), {564, 581, 582, 583})

    def test_operator_order_keyboard_exclusion_and_mouse_fallback(self):
        spec = load()
        states = spec["incident"]["screenshot_states"]
        self.assertEqual(states[0]["target"], "SineAudio DS6345")
        self.assertEqual(states[0]["priority"], 1)
        self.assertEqual(states[0]["audible_playback"], "UNKNOWN")
        self.assertEqual(states[1]["target"], "ProtoArc EM11 NL")
        self.assertEqual(states[1]["priority"], 2)
        self.assertEqual(states[1]["bluetooth_physical_acceptance"], "UNKNOWN")
        self.assertEqual(states[2]["repair_scope"], "EXCLUDED")
        gates = [gate["id"] for gate in spec["ordered_gates"]]
        self.assertLess(gates.index("SPEAKER_ACCEPTANCE"), gates.index("MOUSE_AFTER_SPEAKER"))
        self.assertEqual(spec["success"]["speaker"], "PHYSICALLY_AUDIBLE")
        self.assertEqual(spec["success"]["speaker_acceptance"], "AUDIO_HEARD_OPERATOR_WITNESS")
        self.assertGreater(spec["success"]["speaker_acceptance_at"], spec["incident"]["screenshot_observed_local"])

    def test_unmerged_audio_tool_cannot_be_assumed_installed(self):
        spec = load()
        tool = spec["current_source"]["conditional_audio_collector"]
        self.assertEqual(tool["source_pr"], 595)
        self.assertEqual(tool["source_state_at_handoff"], "DRAFT_UNMERGED")
        self.assertEqual(tool["implementation_branch_state"], "PRESENT_ON_STRANGLER_BRANCH")
        self.assertEqual(tool["mainline_source_pr"], 604)
        self.assertEqual(tool["mainline_source_state"], "MERGED_MAIN")
        self.assertEqual(tool["native_install_state"], "NOT_ESTABLISHED_BY_SOURCE")
        self.assertIn("Verify", tool["precondition"])
        audio = next(g for g in spec["ordered_gates"] if g["id"] == "SPEAKER_AUDIO_PATH")
        self.assertIn("verified matching source/runtime", audio["condition"])
        self.assertIn("SOURCE_UNAVAILABLE", audio["condition"])
        self.assertEqual(audio["effect"], "READ_ONLY")

    def test_all_mutating_candidate_actions_are_effect_gated(self):
        spec = load()
        stages = spec["ordered_gates"]
        for gate in stages:
            if any(token in gate["id"] for token in ("EXPERIMENT", "MOUSE_AFTER")):
                self.assertIn("APPROVAL", gate["effect"])
        experiment = next(g for g in stages if g["id"] == "SPEAKER_EXPERIMENT")
        self.assertTrue(experiment["allowed_candidates"])
        self.assertIn("RADIO_RESET", experiment["forbidden"])
        self.assertIn("REBOOT", spec["scope"]["deny_without_explicit_approval"])
        self.assertIn("NETWORK_POSTURE_MUTATION", spec["scope"]["deny_without_explicit_approval"])
        self.assertIn("KEYBOARD_MODIFICATION", spec["scope"]["deny_without_explicit_approval"])
        self.assertEqual(spec["current_source"]["dock_usb_ancestry_pr"]["source_state_at_handoff"], "OPEN_UNMERGED")

    def test_proof_axes_and_causal_uncertainty_are_independent(self):
        spec = load()
        self.assertEqual(spec["incident"]["causal_attribution"], "UNKNOWN")
        self.assertEqual(spec["success"]["rca"], "EVIDENCE_LINKED_CAUSE_OR_EXPLICIT_UNKNOWN")
        fields = spec["receipt_fields"]
        for field in ("exact_repo_sha", "collector_exit", "audible_witness",
                      "mouse_fallback_preserved", "event_source_coverage",
                      "setupapi_package_change", "lenovo_process_attribution"):
            self.assertIn(field, fields)
        self.assertIn("NO_REPEAT_ADD_DEVICE_DISCOVERY", spec["replay_protections"])
        self.assertIn("NO_NONEXISTENT_DEFAULT_ADVANCED_DROPDOWN", spec["replay_protections"])

    def test_handoff_has_usable_read_only_commands_and_no_false_live_claim(self):
        text = HANDOFF.read_text(encoding="utf-8")
        for command in ("Capture-DockIncident.cmd -Start", "Recover-BluetoothPeripheral.cmd -Action Inspect",
                        "SasBluetooth.cmd capabilities", "SasBluetooth.cmd list"):
            self.assertIn(command, text)
        for essential in ("SPEAKER PASS", "10:48", "SOURCE_COMMITTED", "HOST_EXECUTED",
                          "AUDIO_HEARD", "MOUSE_BLUETOOTH_VERIFIED", "RCA_ESTABLISHED",
                          "keyboard", "unmerged"):
            self.assertIn(essential, text)
        self.assertIn("not a claim of a dispatched/installed worker", text)


if __name__ == "__main__":
    unittest.main()
