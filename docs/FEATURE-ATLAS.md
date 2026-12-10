# SysAdminSuite Feature Atlas — source and native platform proof (v1.0.0)

**Owner:** [#590](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/590), consumer of [#587](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/587), [#580](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/580), [#585](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/585). **Donor contract:** [MoonWake Feature Atlas](https://github.com/EndeavorEverlasting/Moonwake/blob/main/docs/program/PLATFORM-FEATURE-ATLAS.md) (native projector stays independently functional in this repo).

The repository-owned machine-readable inventory is `harness/api/sas-feature-atlas.v1.json`. Project it with:

```sh
python -m harness.api.sas_feature_atlas
python Tests/survey/test_sas_feature_atlas.py
```

Optional sanitized observation candidates (no device/service/driver IDs, event IDs, usernames, filesystem paths or secrets):

```sh
python -m harness.api.sas_feature_atlas --observations PRIVATE_SANITIZED_CANDIDATE.json
```

**Independent dimensions:** source CANDIDATE vs SOURCE_TESTED vs MERGED_READBACK; platform NATIVE_TESTED, INSTALLED and LIVE_CERTIFIED; evidence admission/authentication; source SHA freshness; applicability including UNKNOWN; verified/unknown denominators. A successful CI runner is not the operator's Windows computer. An offline Linux source test is not a native Windows test. One eligible exact-source runtime can satisfy its test lane without platform unanimity, but independent reviewer, protected effect and merge readback remain separate.

**Historical native evidence fixture:** `harness/evals/sas-feature-atlas-windows-runner-20261210.v1.json` captures four source-bound, read-only Windows runner feature observations against the exact earlier `547a76d437ad4649266209a9a2f09d0eae513c39` revision. For a stale/newer checkout, the Atlas deliberately renders these records as `STALE_SOURCE_REVISION`; it does not borrow their green status for new code. Review the source-bound historical cells with `python -m harness.api.sas_feature_atlas --observations harness/evals/sas-feature-atlas-windows-runner-20261210.v1.json`. A future local Windows-host candidate is generated separately by the registered local-cert command and remains unverified until authenticated.

**Actual historical proof:** SysAdminSuite native Windows runner [workflow run 48559624185](https://github.com/EndeavorEverlasting/SysAdminSuite/actions/runs/48559624185) on exact source `547a76d437ad4649266209a9a2f09d0eae513c39` passed 2/2 service/Intel MCP read-only inspections and separate private SHA-256 receipt verification. This evidence **does not apply to later revisions without new tests**, and Intel count=0 is a valid ephemeral runner observation, not an Intel inventory of the user's PC. GitHub Actions branch tests do not constitute main merge. The verified facts are documented here; this static Atlas does **not** automatically mark them as trusted live host proof.

**Mainline readback:** A verified original GitHub adapter may pass `trusted_source_merges` with an exact candidate SHA, merge SHA, provider PR link and affirmative main-branch readback. The projector **never** treats an untrusted merge declaration or unrelated head as merged, and merge state never installs any platform or proves physical audio. The CLI has no merge-attestation override. Source rows can progress from CANDIDATE to SOURCE_TESTED to MERGED_READBACK independently from native host rows.

**Trusted admission:** `sas_feature_atlas.project(..., trusted_verified_refs=...)` is only for a separate original-provider/host verifier that independently checks the exact source, run status, target and proof. CLI deliberately cannot assert trusted refs. Self-reported `qualification`, local Git HEAD, a local SHA-256 hash, or a copied CI run link is **not** independent authentication. Untrusted records remain reported/unqualified and stale revisions are clearly flagged. The projector emits no raw operational host data or automatically publishes anything.

**Local agent continuation:** use `python -m harness.api.sas_windows_local_cert --expected-head <exact-current-repo-commit> --domains bluetooth,windows-services,intel-drivers` on the admitted Windows checkout. The local tool invokes the existing registered MCP, retains original raw events privately, verifies SHA-256 readback and produces a sanitized, **unverified** feature-candidate file for subsequent independent readback. Protected merge and operator speaker/audio acceptance do not happen automatically; Sine speaker discovery failures remain owned by #580/#564/#581/#582, and this script does not restart drivers/services, pair/unpair devices, or instruct repetition of exhausted UI scans.

**Acceptance:** feature coverage is counted against **known applicable** cells; unknown applicability prevents a false 100%. No native or physical acceptance is inferred from tests that were not actually run. Any later verified local receipt may be contributed via a reviewed sanitized projection into the existing issue/PR lineage, not through silent publishing of private Findings.
