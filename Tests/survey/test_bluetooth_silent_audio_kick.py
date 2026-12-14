"""Strangler: connected-but-silent recovery must expose a deterministic KickSilentAudio path."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_kick_silent_audio_action_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "KickSilentAudio" in invoke
    assert "Invoke-SasBluetoothSilentAudioKick.ps1" in invoke
    assert "InspectAudio" in invoke


def test_kick_sources_exist_and_forbid_radio_unpair() -> None:
    kick_cs = (ROOT / "scripts" / "SasBluetoothAudioKick.cs").read_text(encoding="utf-8")
    kick_ps1 = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioKick.ps1").read_text(encoding="utf-8")
    assert "IAudioClient" in kick_cs or "ISasKickAudioClient" in kick_cs
    assert "ASSOCIATION_PRESERVING_IAUDIOCLIENT_OPEN_START_STOP" in kick_cs
    assert "Does not unpair" in kick_cs or "Does not unpair" in kick_ps1 or "unpair = $false" in kick_ps1
    assert "radio_reset = $false" in kick_ps1
    assert "UNVERIFIED_REQUIRES_OPERATOR_WITNESS" in kick_ps1


def test_already_connected_bypass_is_not_required_for_audio_kick() -> None:
    """Audio kick must not depend on SasBluetooth restore, which no-ops when Connected."""
    kick_ps1 = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioKick.ps1").read_text(encoding="utf-8")
    assert "ALREADY_CONNECTED" not in kick_ps1
    assert "SasBluetooth.cmd" not in kick_ps1


def test_incident_route_exposes_kick_experiment() -> None:
    import json
    contract = json.loads((ROOT / "harness/api/bluetooth-peripheral-incident-route.v1.json").read_text(encoding="utf-8"))
    probe = contract["silent_audio_inspection"]
    assert probe["entrypoint"] == "Recover-BluetoothPeripheral.cmd -Action InspectAudio"
    assert probe["controlled_experiment_entrypoint"] == "Recover-BluetoothPeripheral.cmd -Action KickSilentAudio"


def test_restart_silent_audio_media_action_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "RestartSilentAudioMedia" in invoke
    assert "Invoke-SasBluetoothSilentAudioMediaRestart.ps1" in invoke
    script = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioMediaRestart.ps1").read_text(encoding="utf-8")
    assert "pnputil" in script
    assert "ASSOCIATION_PRESERVING_SINE_STACK_PNP_RESTART" in script
    assert "radio_reset = $false" in script
    assert "unpair = $false" in script


def test_renegotiate_silent_audio_defaults_action_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "RenegotiateSilentAudioDefaults" in invoke
    assert "Invoke-SasBluetoothSilentAudioDefaultFlip.ps1" in invoke
    assert (ROOT / "scripts" / "SasBluetoothAudioDefaultFlip.cs").exists()


def test_ensure_silent_audio_volume_action_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "EnsureSilentAudioVolume" in invoke
    assert "Invoke-SasBluetoothSilentAudioEnsureVolume.ps1" in invoke
    assert (ROOT / "scripts" / "SasBluetoothAudioEnsureVolume.cs").exists()


def test_probe_silent_audio_acoustic_action_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "ProbeSilentAudioAcoustic" in invoke
    assert "Invoke-SasBluetoothSilentAudioAcousticProbe.ps1" in invoke
    cs = (ROOT / "scripts" / "SasBluetoothAudioAcousticProbe.cs").read_text(encoding="utf-8")
    assert "HOST_RENDERING_ACOUSTIC_SILENT" in cs
    assert "PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE" in cs


def test_recover_silent_audio_orchestrator_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "RecoverSilentAudio" in invoke
    assert "Invoke-SasBluetoothSilentAudioRecover.ps1" in invoke
    script = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioRecover.ps1").read_text(encoding="utf-8")
    assert "ASSOCIATION_PRESERVING_SILENT_AUDIO_LADDER" in script
    assert "PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE" in script or "PHYSICAL_SPEAKER" in script
    assert "operator_silence_means" in script
    assert "radio_reset = $false" in script
    assert "unpair = $false" in script


def test_recover_fail_closed_on_recent_physical_gate() -> None:
    script = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioRecover.ps1").read_text(encoding="utf-8")
    assert "RECENT_PHYSICAL_GATE_STILL_OPEN" in script
    assert "skipped_host_ladder" in script
    assert "-Recurse" in script
    assert "Get-ChildItem -LiteralPath $privateRoot -Recurse" in script
    assert "PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE" in script
    assert "AcknowledgePhysicalCycle" in script
    assert "physical-speaker-cycle-" in script
    assert "OPERATOR_ATTESTED_PHYSICAL_SPEAKER_CYCLE" in script
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "AcknowledgePhysicalCycle" in invoke
    route = (ROOT / "harness" / "api" / "bluetooth-peripheral-incident-route.v1.json").read_text(encoding="utf-8")
    assert "physical_cycle_ack_entrypoint" in route
    assert "-AcknowledgePhysicalCycle" in route


def test_field_guide_and_bundle_carry_silent_audio_strangler() -> None:
    guide = (ROOT / "docs" / "field" / "BLUETOOTH-PERIPHERAL-RECOVERY.md").read_text(encoding="utf-8")
    assert "RecoverSilentAudio" in guide
    assert "AcknowledgePhysicalCycle" in guide
    assert "ALREADY_CONNECTED" in guide
    assert "not" in guide.lower() and "audible" in guide.lower()
    prepare = (ROOT / "scripts" / "Prepare-BluetoothPeripheralBundle.ps1").read_text(encoding="utf-8")
    for required in (
        "scripts/Get-SasBluetoothAudioPath.ps1",
        "scripts/Invoke-SasBluetoothSilentAudioRecover.ps1",
        "scripts/Invoke-SasBluetoothSilentAudioKick.ps1",
        "scripts/SasBluetoothAudioKick.cs",
        "scripts/Invoke-SasBluetoothSilentAudioAcousticProbe.ps1",
    ):
        assert required in prepare
    routing = (ROOT / "harness" / "api" / "agent-routing-manifest.json").read_text(encoding="utf-8")
    assert "RecoverSilentAudio not restore-only" in routing
    assert "AcknowledgePhysicalCycle" in routing


def test_acknowledge_audible_witness_is_wired() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "AcknowledgeAudibleWitness" in invoke
    assert "AUDIO_HEARD" in invoke
    guide = (ROOT / "docs" / "field" / "BLUETOOTH-PERIPHERAL-RECOVERY.md").read_text(encoding="utf-8")
    assert "AcknowledgeAudibleWitness" in guide
    route_py = (ROOT / "harness" / "api" / "sas_bluetooth_silent_audio_route.py").read_text(encoding="utf-8")
    assert "audible_witness_entrypoint" in route_py
    assert "bypass_already_connected_restore" in route_py
    handoff = (ROOT / "harness" / "api" / "bluetooth-speaker-first-rca-20261214.v1.json").read_text(encoding="utf-8")
    assert "AcknowledgeAudibleWitness" in handoff
    assert "SPEAKER_SILENT_AUDIO_STRANGLER" in handoff
    assert "NOT_CLAIMED" in handoff


def test_transport_bounce_bypasses_already_connected() -> None:
    invoke = (ROOT / "scripts" / "Invoke-BluetoothPeripheralRecovery.ps1").read_text(encoding="utf-8")
    assert "BounceSilentAudioTransport" in invoke
    bounce_ps1 = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioTransportBounce.ps1").read_text(encoding="utf-8")
    assert "bypass_already_connected" in bounce_ps1
    assert "ALREADY_CONNECTED" not in bounce_ps1 or "bypass" in bounce_ps1
    cs = (ROOT / "scripts" / "SasBluetoothAudioTransportBounce.cs").read_text(encoding="utf-8")
    assert "BluetoothDisconnectDevice" in cs
    assert "BounceExactClassicOrAddress" in cs
    assert "Unpair = false" in cs
    recover = (ROOT / "scripts" / "Invoke-SasBluetoothSilentAudioRecover.ps1").read_text(encoding="utf-8")
    assert "BounceSilentAudioTransport" in recover
