"""Portable negative/positive tests for the Windows full-cycle certification surface."""
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "harness/api/sas_bluetooth_full_cycle_cert.py"
spec = importlib.util.spec_from_file_location("sas_full_cert", SOURCE)
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)

ORDER = ("SOURCE", "BASELINE", "OPERATOR_APPROVAL", "PROFILE_BACKUP", "CACHE_BACKUP",
         "UNPAIR", "ASSOCIATION_ABSENCE", "STALE_PEER_EVICTION",
         "FRESH_DISCOVERY", "FRESH_PAIR", "FINAL_PAIRING", "AUDIO_ENDPOINT", "PROTECTED_INPUT")


def receipt(*, stale=True, unpair=True, action="execute"):
    statuses = {
        "SOURCE": "PASS", "BASELINE": "PASS",
        "OPERATOR_APPROVAL": "LOCAL_INTERACTIVE_CONFIRMED",
        "PROFILE_BACKUP": "PASS", "CACHE_BACKUP": "PASS",
        "UNPAIR": "PASS" if unpair else "NOT_EXECUTED",
        "ASSOCIATION_ABSENCE": "PASS",
        "STALE_PEER_EVICTION": "PASS" if stale else "NOT_EXERCISED",
        "FRESH_DISCOVERY": "PASS", "FRESH_PAIR": "PASS",
        "FINAL_PAIRING": "PASS", "AUDIO_ENDPOINT": "CANDIDATE_NOT_PHYSICAL_PROOF",
        "PROTECTED_INPUT": "PRESENT_NOT_PHYSICALLY_CONFIRMED",
    }
    if action == "inspect":
        statuses = {k: statuses[k] for k in ("SOURCE", "BASELINE")}
    stamp = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
    stages = [{"Stage": k, "Status": statuses[k], "Note": "synthetic",
               "AtUtc": (stamp + timedelta(seconds=i)).isoformat()}
              for i, k in enumerate(ORDER) if k in statuses]
    return {"Schema": mod.SCHEMA, "Action": action, "Target": "EXACT_LOCAL_PRIVATE",
            "SourceAdmission": "LOCAL_CHECKOUT_SHA_ONLY_NOT_PROVIDER_AUTHENTICATED",
            "Result": ("READ_ONLY_PREFLIGHT_COMPLETE" if action == "inspect"
                       else "PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING"),
            "Stages": stages, "AudioPhysical": "NOT_OBSERVED",
            "HostPhysicalInput": "NOT_OBSERVED"}


def stage(r, name):
    return next(x for x in r["Stages"] if x["Stage"] == name)


class FullCertTests(unittest.TestCase):
    def test_positive_full_stale_cache_certification_candidate(self):
        a = mod.evaluate(receipt())
        self.assertTrue(a["exact_stale_cache_eviction_and_repair"])
        self.assertTrue(a["native_unpair_repair"])
        self.assertFalse(a["full_parent_certified"])
        self.assertEqual(a["physical_audio"], "UNVERIFIED")

    def test_stale_case_with_no_observed_pairing(self):
        a = mod.evaluate(receipt(unpair=False))
        self.assertTrue(a["exact_stale_cache_eviction_and_repair"])
        self.assertFalse(a["native_unpair_repair"])

    def test_reconnect_or_clean_unpair_not_stale_certification(self):
        a = mod.evaluate(receipt(stale=False))
        self.assertTrue(a["native_unpair_repair"])
        self.assertFalse(a["exact_stale_cache_eviction_and_repair"])

    def test_read_only_preflight(self):
        a = mod.evaluate(receipt(action="inspect"))
        self.assertTrue(a["read_only_preflight"])
        self.assertFalse(a["code_only_repair_after_local_console_approval"])

    def test_no_grant(self):
        r = receipt()
        stage(r, "OPERATOR_APPROVAL")["Status"] = "NOT_EXECUTED"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_missing_cache_backup(self):
        r = receipt()
        r["Stages"].remove(stage(r, "CACHE_BACKUP"))
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_no_fresh_discovery(self):
        r = receipt()
        stage(r, "FRESH_DISCOVERY")["Status"] = "FAIL"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_no_fresh_pairing(self):
        r = receipt()
        stage(r, "FRESH_PAIR")["Status"] = "UNKNOWN_OR_FAIL"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_no_audio_endpoint_candidate_is_not_recovery(self):
        r = receipt()
        stage(r, "AUDIO_ENDPOINT")["Status"] = "NOT_OBSERVED"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])
        self.assertFalse(mod.evaluate(r)["native_unpair_repair"])

    def test_no_protected_input(self):
        r = receipt()
        stage(r, "PROTECTED_INPUT")["Status"] = "NOT_OBSERVED"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_replay_and_out_of_order_rejected(self):
        r = receipt()
        r["Stages"].append(dict(stage(r, "FRESH_PAIR")))
        with self.assertRaises(mod.EvidenceError):
            mod.evaluate(r)
        r = receipt()
        r["Stages"].reverse()
        with self.assertRaises(mod.EvidenceError):
            mod.evaluate(r)

    def test_non_monotonic_time_rejected(self):
        r = receipt()
        stage(r, "BASELINE")["AtUtc"] = "2000-01-01T00:00:00+00:00"
        with self.assertRaises(mod.EvidenceError):
            mod.evaluate(r)

    def test_raw_identity_rejected(self):
        r = receipt()
        r["Target"] = "speaker mac 001122334455"
        with self.assertRaises(mod.EvidenceError):
            mod.evaluate(r)

    def test_agent_claim_cannot_make_audio_verified(self):
        r = receipt()
        r["AudioPhysical"] = "VERIFIED_BY_AGENT"
        self.assertEqual(mod.evaluate(r)["physical_audio"], "UNVERIFIED")

    def test_wrong_schema_rejected(self):
        r = receipt()
        r["Schema"] = "other"
        with self.assertRaises(mod.EvidenceError):
            mod.evaluate(r)

    def test_no_receipt_from_host_mutation_unknown(self):
        r = receipt()
        r["Result"] = "PARTIAL_OR_UNKNOWN_EFFECT"
        self.assertFalse(mod.evaluate(r)["exact_stale_cache_eviction_and_repair"])

    def test_inspect_with_forged_execute_stages_not_repair(self):
        r = receipt()
        r["Action"] = "inspect"
        self.assertFalse(mod.evaluate(r)["code_only_repair_after_local_console_approval"])

    def test_failed_cache_stage_cannot_pass_clean_unpair(self):
        r = receipt(stale=False)
        stage(r, "STALE_PEER_EVICTION")["Status"] = "FAIL"
        self.assertFalse(mod.evaluate(r)["native_unpair_repair"])

    def test_source_not_provider_authenticated(self):
        a = mod.evaluate(receipt())
        self.assertEqual(a["independent_host_origin"], "NOT_AUTHENTICATED")

    def test_cmd_routes_into_existing_sas_front_door(self):
        s = (ROOT / "SasBluetooth.cmd").read_text(encoding="utf-8")
        self.assertIn('if /I "%~1"=="certify-full"', s)
        self.assertIn("SasBluetooth.ps1", s)
        self.assertIn("Invoke-SasBluetoothFullLifecycleCert.ps1", s)

    def test_native_backend_exact_no_broad_eviction(self):
        s = (ROOT / "scripts/SasBluetoothPairing.cs").read_text(encoding="utf-8")
        self.assertIn("UnpairAsync()", s)
        self.assertIn("UnpairExactClassic", s)
        self.assertIn("DiscoverFreshExactClassic", s)
        self.assertIn("PairFreshExactClassic", s)
        self.assertIn("System.Devices.Aep.DeviceAddress", s)

    def test_host_runner_preserves_sensitive_boundaries(self):
        s = (ROOT / "scripts/Invoke-SasBluetoothFullLifecycleCert.ps1").read_text(encoding="utf-8")
        for needle in ("Get-FileHash", "reg.exe export", "Read-Host", "Remove-Item -LiteralPath $peerKey",
                       "PRINT_SCREEN_PREFERENCE_DRIFT", "EXACT_FRESH_DISCOVERY_NOT_OBSERVED",
                       "FRESH_PAIRING_NOT_CONFIRMED", "PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING"):
            self.assertIn(needle, s)
        self.assertNotIn("Remove-PnpDevice", s)
        self.assertNotIn("pnputil /delete-driver", s)
        self.assertNotIn("reg.exe add", s)


if __name__ == "__main__":
    unittest.main()
