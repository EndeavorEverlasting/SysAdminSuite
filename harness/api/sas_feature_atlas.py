#!/usr/bin/env python3
"""SysAdminSuite native Feature Atlas: pure, source-pinned, privacy-preserving view.

The canonical policy donor is MoonWake's Platform Feature Atlas. This smaller
project owner never authenticates a host or GitHub provider by itself. A
verified-evidence set must arrive from a SEPARATE trusted original-source
adapter; the CLI accepts no user-supplied "trust me" switch.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "harness/api/sas-feature-atlas.v1.json"
SCHEMA = "sas.feature-atlas/v1"
OBS_SCHEMA = "sas.feature-atlas-observations/v1"
VIEW_SCHEMA = "sas.feature-atlas-view/v1"
SHA = re.compile(r"[0-9a-f]{40}\Z")
ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,95}\Z")
ISSUE = re.compile(r"https://github\.com/EndeavorEverlasting/SysAdminSuite/issues/[1-9][0-9]*\Z")
PROOF = re.compile(
    r"(?:https://github\.com/EndeavorEverlasting/(?:SysAdminSuite|Moonwake)/"
    r"(?:issues|pull|commit)/[A-Za-z0-9._-]+|"
    r"https://github\.com/EndeavorEverlasting/SysAdminSuite/actions/runs/[0-9]+|"
    r"local:sha256:[0-9a-f]{64})\Z"
)
STAGES = frozenset({"SOURCE_TESTED", "NATIVE_TESTED", "INSTALLED", "LIVE_CERTIFIED", "BLOCKED"})
APPLICABILITY = frozenset({"APPLICABLE", "NOT_APPLICABLE", "UNKNOWN"})
TRUSTED = "ADMITTED_BY_ORIGINAL_PROVIDER_OR_HOST"
REPORT = "REPORTED_UNVERIFIED"
ALLOWED_OBSERVATION = frozenset({
    "feature_id", "platform_id", "source_sha", "stage", "evidence_ref",
    "observed_at", "qualification", "executed", "passed",
    "runtime_observed", "physical_acceptance_observed",
})


class AtlasError(ValueError):
    """An invalid or overstated Atlas record. Never leak raw inputs."""


def _sha(value: object) -> bool:
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _proof(value: object) -> bool:
    return isinstance(value, str) and PROOF.fullmatch(value) is not None


def _time(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return ts.tzinfo is not None and ts.utcoffset() is not None
    except ValueError:
        return False


def current_revision() -> str | None:
    """Local git identity is a freshness hint, never remote attestation."""
    try:
        p = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                           capture_output=True, text=True, check=False, timeout=6)
        candidate = p.stdout.strip()
        return candidate if p.returncode == 0 and _sha(candidate) else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def load_manifest() -> dict:
    if MANIFEST.is_symlink() or not MANIFEST.is_file():
        raise AtlasError("ATLAS_MANIFEST_UNAVAILABLE")
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _validated_manifest(manifest: dict) -> tuple[list[dict], list[dict]]:
    if (not isinstance(manifest, dict) or set(manifest) !=
            {"schema_version", "contract_version", "repository", "platforms", "features"}
            or manifest["schema_version"] != SCHEMA
            or manifest["repository"] != "EndeavorEverlasting/SysAdminSuite"
            or not isinstance(manifest.get("contract_version"), str)
            or not manifest["contract_version"].startswith("1.")):
        raise AtlasError("ATLAS_MANIFEST_INVALID")
    platforms, features = manifest["platforms"], manifest["features"]
    if (not isinstance(platforms, list) or not 1 <= len(platforms) <= 24
            or not isinstance(features, list) or not 1 <= len(features) <= 150):
        raise AtlasError("ATLAS_COLLECTION_INVALID")
    seen_platforms = set()
    for p in platforms:
        if (not isinstance(p, dict) or set(p) != {"id", "harness", "runtime", "label"}
                or not isinstance(p["id"], str) or not ID.fullmatch(p["id"])
                or any(not isinstance(p[k], str) or not p[k] or len(p[k]) > 90
                       for k in ("harness", "runtime", "label"))
                or p["id"] in seen_platforms):
            raise AtlasError("ATLAS_PLATFORM_INVALID_OR_DUPLICATED")
        seen_platforms.add(p["id"])
    seen_features = set()
    for f in features:
        if (not isinstance(f, dict) or set(f) !=
                {"id", "name", "issue_url", "source_path", "acceptance", "applicability"}
                or not isinstance(f["id"], str) or not ID.fullmatch(f["id"])
                or f["id"] in seen_features or not isinstance(f["name"], str)
                or not f["name"] or len(f["name"]) > 130
                or not isinstance(f["issue_url"], str) or not ISSUE.fullmatch(f["issue_url"])
                or f["acceptance"] not in ("READ_ONLY_OBSERVATION", "MCP_LIFECYCLE", "PHYSICAL_AUDIO")
                or not isinstance(f["applicability"], dict)
                or set(f["applicability"]) != seen_platforms
                or any(s not in APPLICABILITY for s in f["applicability"].values())
                or not isinstance(f["source_path"], str)
                or not re.fullmatch(r"[a-zA-Z0-9._/-]+", f["source_path"])
                or ".." in Path(f["source_path"]).parts
                or Path(f["source_path"]).is_absolute()):
            raise AtlasError("ATLAS_FEATURE_INVALID_OR_DUPLICATED")
        source = ROOT / f["source_path"]
        if source.is_symlink() or not source.is_file() or ROOT.resolve() not in source.resolve().parents:
            raise AtlasError("ATLAS_FEATURE_SOURCE_MISSING")
        seen_features.add(f["id"])
    return platforms, features


def project(manifest: dict, observations: list[dict] | None = None, *,
            source_sha: str | None = None,
            trusted_verified_refs: frozenset[str] = frozenset(),
            trusted_source_merges: dict[str, dict] | None = None) -> dict:
    """No provider/source/host trust is inferred from an input JSON label."""
    platforms, features = _validated_manifest(manifest)
    if source_sha is not None and not _sha(source_sha):
        raise AtlasError("ATLAS_SOURCE_REVISION_INVALID")
    if (not isinstance(trusted_verified_refs, frozenset)
            or any(not _proof(x) for x in trusted_verified_refs)):
        raise AtlasError("ATLAS_TRUSTED_REFERENCE_INVALID")
    observations = [] if observations is None else observations
    if not isinstance(observations, list) or len(observations) > 1000:
        raise AtlasError("ATLAS_OBSERVATIONS_INVALID")
    known = {f["id"]: f for f in features}
    merged_sources = {}
    source_merges = {} if trusted_source_merges is None else trusted_source_merges
    if not isinstance(source_merges, dict):
        raise AtlasError("ATLAS_MERGE_ATTESTATIONS_INVALID")
    for fid, record in source_merges.items():
        if fid not in known or not isinstance(record, dict) or set(record) != {
            "candidate_sha", "merge_commit_sha", "provider_ref",
            "merged", "main_readback_verified"
        } or not _sha(record["candidate_sha"]) or not _sha(record["merge_commit_sha"])                 or not _proof(record["provider_ref"])                 or type(record["merged"]) is not bool                 or type(record["main_readback_verified"]) is not bool:
            raise AtlasError("ATLAS_PROVIDER_MERGE_INVALID")
        if (source_sha == record["candidate_sha"]
                and record["merged"] is True
                and record["main_readback_verified"] is True
                and record["provider_ref"] in trusted_verified_refs):
            merged_sources[fid] = record
    platform_ids = {p["id"] for p in platforms}
    cells = {}
    seen = set()
    for obs in observations:
        if (not isinstance(obs, dict) or set(obs) - ALLOWED_OBSERVATION
                or not ALLOWED_OBSERVATION - {"runtime_observed", "physical_acceptance_observed"} <= set(obs)):
            raise AtlasError("ATLAS_OBSERVATION_UNSAFE")
        fid, pid = obs["feature_id"], obs["platform_id"]
        if fid not in known or pid not in platform_ids or (fid, pid) in seen:
            raise AtlasError("ATLAS_UNBOUND_OR_DUPLICATE_OBSERVATION")
        seen.add((fid, pid))
        if known[fid]["applicability"][pid] != "APPLICABLE":
            raise AtlasError("ATLAS_OBSERVATION_NOT_APPLICABLE")
        if (not _sha(obs["source_sha"]) or obs["stage"] not in STAGES
                or not _proof(obs["evidence_ref"]) or not _time(obs["observed_at"])
                or obs["qualification"] not in (TRUSTED, REPORT)
                or type(obs["executed"]) is not bool or type(obs["passed"]) is not bool
                or ("runtime_observed" in obs and type(obs["runtime_observed"]) is not bool)
                or ("physical_acceptance_observed" in obs and
                    type(obs["physical_acceptance_observed"]) is not bool)):
            raise AtlasError("ATLAS_OBSERVATION_INVALID")
        same = source_sha is not None and obs["source_sha"] == source_sha
        admitted = (same and obs["qualification"] == TRUSTED
                    and obs["evidence_ref"] in trusted_verified_refs
                    and obs["executed"] is True and obs["passed"] is True
                    and (obs["stage"] not in ("INSTALLED", "LIVE_CERTIFIED")
                         or obs.get("runtime_observed") is True)
                    and (obs["stage"] != "LIVE_CERTIFIED"
                         or known[fid]["acceptance"] != "PHYSICAL_AUDIO"
                         or obs.get("physical_acceptance_observed") is True))
        cells[(fid, pid)] = {
            "feature_id": fid, "platform_id": pid,
            "reported_stage": obs["stage"],
            "effective_stage": obs["stage"] if admitted else None,
            "evidence_admission": ("QUALIFIED" if admitted else
                                   "STALE_SOURCE_REVISION" if not same else
                                   "NOT_AUTHENTICATED"),
            "evidence_ref": obs["evidence_ref"],
            "observed_at": obs["observed_at"],
        }
    rows = []
    for feature in features:
        fid = feature["id"]
        supported_test = any(c.get("evidence_admission") == "QUALIFIED"
                             and c.get("effective_stage") in ("SOURCE_TESTED", "NATIVE_TESTED",
                                                               "INSTALLED", "LIVE_CERTIFIED")
                             for (candidate_id, _), c in cells.items() if candidate_id == fid)
        source_state = ("MERGED_READBACK" if fid in merged_sources
                        else "SOURCE_TESTED" if supported_test
                        else "CANDIDATE_NOT_MERGED_ATTESTED")
        row = {"id": fid, "name": feature["name"],
               "issue_url": feature["issue_url"], "source_path": feature["source_path"],
               "acceptance": feature["acceptance"],
               "source_state": source_state,
               "source_merge_commit_sha": (merged_sources[fid]["merge_commit_sha"]
                                           if fid in merged_sources else None),
               "source_merge_provider_ref": (merged_sources[fid]["provider_ref"]
                                            if fid in merged_sources else None),
               "platforms": []}
        for platform in platforms:
            pid = platform["id"]
            status = cells.get((feature["id"], pid))
            row["platforms"].append({
                "platform_id": pid, "applicability": feature["applicability"][pid],
                **(status or {"reported_stage": None, "effective_stage": None,
                              "evidence_admission": "NOT_ASSESSED",
                              "evidence_ref": None, "observed_at": None})
            })
        rows.append(row)
    coverage = []
    for platform in platforms:
        pid = platform["id"]
        applicable = [c for r in rows for c in r["platforms"]
                      if c["platform_id"] == pid and c["applicability"] == "APPLICABLE"]
        unknown = sum(f["applicability"][pid] == "UNKNOWN" for f in features)
        admitted = sum(c["evidence_admission"] == "QUALIFIED" for c in applicable)
        live = sum(c["effective_stage"] == "LIVE_CERTIFIED" for c in applicable)
        coverage.append({"platform_id": pid, "known_applicable": len(applicable),
                         "unknown_applicability": unknown, "qualified_cells": admitted,
                         "live_certified_cells": live,
                         "denominator_partial": bool(unknown),
                         "coverage_ratio_known": admitted / len(applicable) if applicable else None,
                         "repository_complete_claim": False})
    return {"schema_version": VIEW_SCHEMA, "contract_version": manifest["contract_version"],
            "repository": manifest["repository"],
            "source_revision": source_sha, "source_revision_proof": "LOCAL_GIT_NOT_REMOTE_VERIFIED",
            "source_merged_readback": all(row["source_state"] == "MERGED_READBACK" for row in rows),
            "host_or_provider_authenticated_by_cli": False,
            "features": rows, "coverage": coverage, "feature_count": len(rows),
            "observation_count": len(observations),
            "other_platforms_required_for_source_merge": False}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pure SysAdminSuite source and platform Feature Atlas")
    parser.add_argument("--observations", help="Sanitized source-anchored observation candidates JSON")
    args = parser.parse_args(argv)
    try:
        observations = None
        if args.observations:
            path = Path(args.observations)
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 300_000:
                raise AtlasError("ATLAS_OBSERVATIONS_UNAVAILABLE")
            payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or set(payload) != {"schema_version", "observations"} \
                    or payload["schema_version"] != OBS_SCHEMA:
                raise AtlasError("ATLAS_OBSERVATIONS_SCHEMA_INVALID")
            observations = payload["observations"]
        print(json.dumps(project(load_manifest(), observations,
                                 source_sha=current_revision()), sort_keys=True))
        return 0
    except (AtlasError, OSError, ValueError, TypeError) as exc:
        # Never echo raw host data, private paths or arbitrary JSON.
        print(json.dumps({"schema_version": VIEW_SCHEMA, "status": "BLOCKED",
                          "reason": str(exc) if isinstance(exc, AtlasError) else
                          "ATLAS_UNAVAILABLE"}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
