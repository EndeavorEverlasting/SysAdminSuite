# MoonWake Gear Source Consumption — SysAdminSuite

Owner: MoonWake `EndeavorEverlasting/Moonwake` (issue #1404). Consumer: SysAdminSuite (issue #605).
This is a read-only **upstream source-attestation entrypoint**, not a local Gear implementation or permission to control Windows power.

## Mandatory routing

When the authenticated operator **invokes** 12th Gear/Twelfth Gear on SysAdminSuite, resolve the *current* MoonWake authority before walking it. A quotation, prior title, example, "what if," or discussion *about* Gear is not authenticated invocation. Preserve the original parent objective and exact user corrections; a source parser or request string cannot establish actor identity.

From a verified SysAdminSuite checkout with Node 22+:

```shell
node harness/api/sas_moonwake_gear_consumer.cjs --include-source
```

This single read-only call checks MoonWake's **current main commit**, `gear-channel-registry.v1.json`, the selected Gear skill and its lifecycle contract, all bound to the **same exact main SHA** and checked against GitHub blob hashes. The output is a source selection receipt, optionally including the skill text and lifecycle contract. An admitted/current *source* does not prove the host has the native MoonWake walker installed, its inherited stages executed, independent Trust Ladder acceptance, provider merge or live effect. If a native adapter is absent, continue admissible procedural, provider-grounded work under the *actual current MoonWake skill* while reporting unavailable stages honestly. Do not replace them with simulations or copy this skill into SysAdminSuite.

The upstream aliases, lifecycle order, source version, and release admission remain defined in MoonWake; the consumer does **not** implement another compiler, trust scorer, release registry, scheduler or Walker. The default read-only observer is intentionally narrower than the full Twelfth Gear runner. If provider access fails, mark `UPSTREAM_UNAVAILABLE`, do not assume the Gear does not exist and do not silently substitute a previous candidate or Eleventh Gear. Approved independent safe work may proceed without a false Twelfth Gear claim.

## Safety separation: Shutdown Reliability

SysAdminSuite #605 is explicit: **S5 full shutdown and intentional physical cold-boot**, no retained S0/S3/S4 or hybrid shutdown as the requested Off state. The upstream Gear contract does **not** grant device or account authority. Existing #605 G3 approval for a particular Windows setting change and G4 approval for a real shutdown must still be obtained separately. No remote powercfg, shutdown, UEFI/BIOS, scheduled task or wake-device mutation from this adapter. A merged code commit does not lift the workstation-mutation HOLD.

## Proof states

`UPSTREAM_CURRENT_SOURCE_VERIFIED`: current registry/skill/contract read at one Git commit, with verified blobs. `UPSTREAM_GEAR_NOT_ADMITTED`: current entry absent (a candidate does not count). `UPSTREAM_SOURCE_INVALID`: schema, identity, path or blob integrity mismatch. `UPSTREAM_UNAVAILABLE`: connection unavailable. These are **source-selection outcomes only**. Keep `native_execution=NOT_ATTESTED`, `host_installation=NOT_ATTESTED`, and `mutation_performed=false` unless a separate qualified MoonWake native runtime independently proves otherwise.

## Offline tests and CI

```shell
node --test Tests/survey/test_moonwake_gear_consumer.cjs
node harness/api/sas_moonwake_gear_consumer.cjs --help
```

Tests cover a current selection, candidate-only and missing Gear, malformed Git SHA/paths/contracts, changed/tampered blobs, provider outage, exact-current-commit binding, no hardcoded stage list and absence of any hardware effect. The non-network fixtures never pretend to certify live GitHub source or an installed Windows host. The GitHub workflow runs these on subsequent pushes; inspect whether steps **actually ran**, not merely whether a check was created. Do not add a new PR merely to make an issue-only record.
