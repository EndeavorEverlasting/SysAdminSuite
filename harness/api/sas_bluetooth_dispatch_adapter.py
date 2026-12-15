#!/usr/bin/env python3
"""SysAdminSuite read-only consumer of MoonWake's sanitized case dispatch.

Never obeys source-transcript commands or grants host authority. Reuses the
existing SasBluetooth.cmd front door; Windows probe is opt-in and read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

SCHEMA = 'moonwake.eighth-case-dispatch/v1'
RESULT = 'sas.bluetooth-dispatch-consumer/v1'
ROOT = Path(__file__).resolve().parents[2]
CASE_OWNER = {'RUNTIME_RECONCILIATION': 580, 'RECOVERY_REPLAY_CANARY': 581,
              'EXHAUSTED_ACTION_GUARD': 582, 'SOURCE_AND_ATLAS': 590}
FOREIGN_ISSUES = {'PARENT_AND_REPORT_GATE': 553, 'CROSS_HARNESS_DISPATCH': 1064,
                  'CAUSAL_PROVENANCE': 998, 'EVALUATION_RECEIPT': 1000}
READ_ONLY = ('capabilities', 'list', 'profile-list')
EXPECTED_GATES = {'RUNTIME_RECONCILIATION': 'LOCAL_HOST_READBACK',
                  'RECOVERY_REPLAY_CANARY': 'HOST_EFFECT_AUTHORITY_REQUIRED',
                  'EXHAUSTED_ACTION_GUARD': 'SOURCE_ONLY',
                  'SOURCE_AND_ATLAS': 'SOURCE_ONLY'}
HEX = re.compile(r'^[0-9a-f]{64}$')


class ConsumerError(ValueError):
    pass


def consume(receipt: dict) -> dict:
    if (not isinstance(receipt, dict) or receipt.get('schema') != SCHEMA
            or not isinstance(receipt.get('source'), dict)
            or receipt['source'].get('privacy') != 'LOCAL_PRIVATE'
            or receipt['source'].get('proof_ceiling') != 'TRANSCRIPT_ONLY'
            or type(receipt['source'].get('records')) is not int
            or not 1 <= receipt['source']['records'] <= 2000
            or not isinstance(receipt['source'].get('sha256'), str)
            or not HEX.fullmatch(receipt['source']['sha256'])
            or not isinstance(receipt.get('dispatch'), list)):
        raise ConsumerError('INVALID_LOCAL_SOURCE_RECEIPT')
    ids = set()
    tasks = []
    for task in receipt['dispatch']:
        if not isinstance(task, dict) or set(task) != {
                'id', 'owner_repo', 'owner_issue', 'gate', 'action', 'status'}:
            raise ConsumerError('INVALID_DISPATCH_ENVELOPE')
        ident = task['id']
        if not isinstance(ident, str) or ident in ids:
            raise ConsumerError('REPLAYED_OR_INVALID_TASK')
        ids.add(ident)
        if task['owner_repo'] != 'SysAdminSuite':
            if (task['owner_repo'] != 'Moonwake' or task['status'] != 'READY_FOR_OWNER_RECONCILIATION_NOT_EXECUTED'
                    or ident not in FOREIGN_ISSUES or task['owner_issue'] != FOREIGN_ISSUES[ident]
                    or task['gate'] not in ('SOURCE_ONLY', 'INDEPENDENT_WITNESS_REQUIRED')):
                raise ConsumerError('UNSAFE_FOREIGN_DISPATCH')
            continue
        if (ident not in CASE_OWNER or task['owner_issue'] != CASE_OWNER[ident]
                or task['gate'] != EXPECTED_GATES[ident]
                or task['status'] != 'READY_FOR_OWNER_RECONCILIATION_NOT_EXECUTED'
                or not isinstance(task['action'], str)):
            raise ConsumerError('WRONG_LOCAL_ISSUE_OR_GRANT')
        tasks.append({'task': ident, 'owner_issue': task['owner_issue'],
                      'mode': 'READ_ONLY_CAPABILITIES_FIRST' if ident == 'RUNTIME_RECONCILIATION'
                              else 'SOURCE_OR_APPROVAL_BOUNDARY',
                      'status': 'NOT_DISPATCHED',
                      'host_mutation_authority': 'NONE'})
    if set(CASE_OWNER) - ids or set(FOREIGN_ISSUES) - ids:
        raise ConsumerError('INCOMPLETE_PARENT_LANES')
    return {'schema': RESULT, 'source': 'MOONWAKE_PRIVATE_CASE_RECEIPT',
            'proof_ceiling': 'ADVISORY_NO_HOST_EFFECT', 'tasks': tasks,
            'next_safe_host_command': ['SasBluetooth.cmd', READ_ONLY[0]],
            'requires_trusted_host_readback': True, 'runtime_executed': False}



def _current_canonical_checkout(runner) -> bool:
    """Read-only path and independent live origin HEAD probe; never git fetch/merge."""
    resolver = ROOT / 'scripts' / 'Resolve-SasCanonicalDevelopmentPath.ps1'
    if not resolver.is_file() or resolver.is_symlink():
        return False

    def call(argv, timeout=20):
        try:
            return runner(argv, cwd=str(ROOT), timeout=timeout, shell=False,
                          capture_output=True, text=True)
        except (OSError, subprocess.TimeoutExpired):
            return None

    path = call(['powershell.exe', '-NoProfile', '-NonInteractive', '-File',
                 str(resolver), '-CandidatePath', str(ROOT), '-RequireCheckout', '-AsJson'])
    try:
        if not path or path.returncode != 0 or json.loads(path.stdout).get('candidate_classification') != 'CANONICAL_DEVELOPMENT':
            return False
    except (ValueError, AttributeError, TypeError):
        return False
    def git(*args):
        return call(['git', '-C', str(ROOT), *args])

    status = git('status', '--porcelain')
    if not status or status.returncode != 0 or status.stdout.strip():
        return False
    branch = git('branch', '--show-current')
    if not branch or branch.returncode != 0 or branch.stdout.strip() != 'main':
        return False
    # Git url.*.insteadOf may rewrite an approved raw origin to a local mirror.
    # --get-url reports the *effective* URL after rewrites; no host operation
    # runs unless it matches a canonical provider endpoint exactly.
    effective = git('ls-remote', '--get-url', 'origin')
    trusted = {
        'https://github.com/EndeavorEverlasting/SysAdminSuite',
        'https://github.com/EndeavorEverlasting/SysAdminSuite.git',
        'git@github.com:EndeavorEverlasting/SysAdminSuite',
        'git@github.com:EndeavorEverlasting/SysAdminSuite.git',
        'ssh://git@github.com/EndeavorEverlasting/SysAdminSuite',
        'ssh://git@github.com/EndeavorEverlasting/SysAdminSuite.git',
    }
    if not effective or effective.returncode != 0 or effective.stdout.strip() not in trusted:
        return False
    remote = git('ls-remote', '--symref', 'origin', 'HEAD')
    if not remote or remote.returncode != 0:
        return False
    parts = remote.stdout.strip().splitlines()
    if len(parts) != 2 or parts[0].split() != ['ref:', 'refs/heads/main', 'HEAD']:
        return False
    sha = parts[1].split()
    if len(sha) != 2 or sha[1] != 'HEAD' or not re.fullmatch(r'[0-9a-f]{40}', sha[0]):
        return False
    local = git('rev-parse', 'HEAD')
    return bool(local and local.returncode == 0 and local.stdout.strip() == sha[0])


def probe_capabilities(*, runner=subprocess.run, os_name: str | None = None) -> dict:
    """One bounded exact read-only local tool invocation, with injectable runner."""
    if (os_name or os.name) != 'nt':
        return {'status': 'HOST_UNAVAILABLE', 'runtime_executed': False}
    entry = ROOT / 'SasBluetooth.cmd'
    if not _current_canonical_checkout(runner):
        return {'status': 'CHECKOUT_FRESHNESS_NOT_VERIFIED', 'runtime_executed': False}
    if not entry.is_file() or entry.is_symlink():
        return {'status': 'UNTRUSTED_OR_MISSING_FRONT_DOOR', 'runtime_executed': False}
    try:
        process = runner([str(entry), 'capabilities'], cwd=str(ROOT), timeout=20,
                         shell=False, capture_output=True, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return {'status': 'READ_ONLY_PROBE_FAILED', 'runtime_executed': False}
    # Raw host stdout may contain personal device/Windows inventory: never print.
    return {'status': 'READ_ONLY_PROBE_PASS' if process.returncode == 0 else 'READ_ONLY_PROBE_FAILED',
            'runtime_executed': True, 'exit_code': process.returncode,
            'private_output_sha256': hashlib.sha256(process.stdout.encode('utf-8')).hexdigest()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--probe-capabilities', action='store_true',
                        help='opt-in read-only local Windows capabilities check')
    args = parser.parse_args(argv)
    try:
        if args.receipt.stat().st_size > 2 * 1024 * 1024:
            raise ConsumerError('RECEIPT_TOO_LARGE')
        plan = consume(json.loads(args.receipt.read_text(encoding='utf-8')))
        if args.probe_capabilities:
            plan['probe'] = probe_capabilities()
            plan['runtime_executed'] = plan['probe']['runtime_executed']
    except (OSError, ValueError, TypeError, KeyError) as exc:
        reason = str(exc) if isinstance(exc, ConsumerError) else 'INVALID_RECEIPT_OR_IO'
        print(json.dumps({'schema': RESULT, 'status': 'REFUSED', 'reason': reason}))
        return 2
    print(json.dumps(plan, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
