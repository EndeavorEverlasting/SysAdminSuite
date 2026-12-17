'use strict';
/**
 * Read-only MoonWake upstream Gear source selection for SysAdminSuite.
 * Gear stages, aliases, admission and runtime execution remain owned by MoonWake.
 * No locally stored Gear copy, local stage dispatcher or power-setting mutation.
 */
const https = require('node:https');
const crypto = require('node:crypto');
const REPO = 'EndeavorEverlasting/Moonwake';
const REGISTRY = 'harness/contracts/gear-channel-registry.v1.json';
const SHA = /^[a-f0-9]{40}$/i;
const SAFE_PATH = /^(?:skills|harness\/contracts)\/(?!.*(?:^|\/)\.\.?\/)[a-zA-Z0-9_./-]+$/;

class SourceError extends Error {
  constructor(status, message) { super(message); this.name = 'SourceError'; this.status = status; }
}
function assertSha(value) {
  if (typeof value !== 'string' || !SHA.test(value))
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Unverified upstream commit or blob SHA');
  return value.toLowerCase();
}
function assertPath(value) {
  if (typeof value !== 'string' || !SAFE_PATH.test(value) || value.split('/').some(x => x === '.' || x === '..'))
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Invalid upstream canonical path');
  return value;
}
function gitBlobSha(content) {
  const data = Buffer.from(content, 'utf8');
  return crypto.createHash('sha1').update(Buffer.from(`blob ${data.length}\0`)).update(data).digest('hex');
}
function decodeGitHubContent(raw, expectedPath) {
  if (!raw || raw.type !== 'file' || raw.path !== expectedPath || raw.encoding !== 'base64' ||
      typeof raw.content !== 'string')
    throw new SourceError('UPSTREAM_SOURCE_INVALID', `Invalid upstream file response for ${expectedPath}`);
  const content = Buffer.from(raw.content.replace(/\s/g, ''), 'base64').toString('utf8');
  if (gitBlobSha(content) !== assertSha(raw.sha))
    throw new SourceError('UPSTREAM_SOURCE_INVALID', `Blob digest mismatch: ${expectedPath}`);
  return { path: expectedPath, blob_sha: raw.sha.toLowerCase(), content };
}
function checkedJson(s, label) {
  try { return JSON.parse(s); }
  catch { throw new SourceError('UPSTREAM_SOURCE_INVALID', `Invalid JSON: ${label}`); }
}
/** The caller supplies source evidence; no natural-language invocation inference. */
async function resolveCurrent(reader, gearId = 'twelfth-gear', includeSource = false) {
  if (!/^[a-z][a-z0-9-]{0,70}$/.test(gearId))
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Invalid canonical Gear ID');
  const head = assertSha(await reader.head());
  const registryFile = decodeGitHubContent(await reader.file(REGISTRY, head), REGISTRY);
  const registry = checkedJson(registryFile.content, REGISTRY);
  if (registry.schema_version !== 'moonwake.gear-channel-registry/v1' || registry.default_channel !== 'current' ||
      !registry.skills || typeof registry.skills !== 'object')
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Unsupported MoonWake registry');
  const gear = registry.skills[gearId];
  const selected = gear && gear.channels && gear.channels.current;
  const context = {
    upstream_repository: REPO, upstream_main_sha: head, registry_blob_sha: registryFile.blob_sha,
    registry_path: REGISTRY, requested_gear_id: gearId, selected_channel: 'current',
    target_runtime: 'SysAdminSuite', mutation_performed: false,
    native_execution: 'NOT_ATTESTED', host_installation: 'NOT_ATTESTED',
    physical_power_effects: 'FORBIDDEN_WITHOUT_SEPARATE_OPERATOR_APPROVAL',
  };
  if (!selected) return { status: 'UPSTREAM_GEAR_NOT_ADMITTED', ...context };
  if (selected.skill_id !== gearId || typeof selected.admission !== 'string' ||
      selected.candidate_banner_required === true)
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Current entry has inconsistent identity or candidate banner');
  const skillPath = assertPath(selected.canonical_source);
  const contractPath = assertPath(selected.lifecycle_contract);
  if (!skillPath.startsWith('skills/') || !skillPath.endsWith('/SKILL.md') ||
      !contractPath.startsWith('harness/contracts/') || !contractPath.endsWith('.json'))
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Current Gear paths are not canonical');
  const [skillFile, contractFile] = await Promise.all([
    reader.file(skillPath, head).then(x => decodeGitHubContent(x, skillPath)),
    reader.file(contractPath, head).then(x => decodeGitHubContent(x, contractPath)),
  ]);
  const contract = checkedJson(contractFile.content, contractPath);
  if (contract.id !== gearId || !Array.isArray(contract.stage_order) ||
      contract.stage_order.length === 0 || new Set(contract.stage_order).size !== contract.stage_order.length)
    throw new SourceError('UPSTREAM_SOURCE_INVALID', 'Current Gear lifecycle identity or stage sequence invalid');
  const output = {
    status: 'UPSTREAM_CURRENT_SOURCE_VERIFIED', ...context,
    admission: selected.admission, skill_path: skillPath, skill_blob_sha: skillFile.blob_sha,
    lifecycle_path: contractPath, lifecycle_blob_sha: contractFile.blob_sha,
    lifecycle_release: contract.release || null, inherited_stage_count: contract.stage_order.length,
    instruction: 'Load and walk the upstream source in the authorized agent runtime; this readback is not an executed Gear stage.',
  };
  if (includeSource) {
    output.skill_source = skillFile.content;
    output.lifecycle_contract = contract;
  }
  return output;
}
function getGitHubJson(path) {
  return new Promise((resolve, reject) => {
    const req = https.get({ hostname: 'api.github.com', path,
      headers: { 'User-Agent': 'SysAdminSuite-Upstream-Gear-ReadOnly', 'Accept': 'application/vnd.github+json' },
      timeout: 10000 }, res => {
      let bytes = 0, content = '';
      if (res.statusCode !== 200) { res.resume(); reject(new SourceError('UPSTREAM_UNAVAILABLE', `GitHub HTTP ${res.statusCode}`)); return; }
      res.setEncoding('utf8');
      res.on('data', chunk => {
        bytes += Buffer.byteLength(chunk);
        if (bytes > 2000000) { req.destroy(new SourceError('UPSTREAM_UNAVAILABLE', 'Upstream response too large')); return; }
        content += chunk;
      });
      res.on('end', () => { try { resolve(checkedJson(content, 'GitHub response')); } catch(e) { reject(e); } });
      res.on('error', reject);
    });
    req.on('timeout', () => req.destroy(new SourceError('UPSTREAM_UNAVAILABLE', 'Upstream timed out')));
    req.on('error', reject);
  });
}
function githubReader() {
  const base = `/repos/${REPO}`;
  return {
    async head() {
      const branch = await getGitHubJson(`${base}/branches/main`);
      return branch.commit && branch.commit.sha;
    },
    async file(path, head) {
      assertPath(path); assertSha(head);
      const encoded = path.split('/').map(encodeURIComponent).join('/');
      return getGitHubJson(`${base}/contents/${encoded}?ref=${head}`);
    },
  };
}
async function main(args) {
  if (args.includes('--help')) {
    process.stdout.write('SysAdminSuite MoonWake source observer (read-only)\nUsage: node sas_moonwake_gear_consumer.cjs [--gear-id twelfth-gear] [--include-source]\n');
    return 0;
  }
  if (args.some(x => !['--gear-id', '--include-source', 'twelfth-gear'].includes(x)) ||
      (args.includes('--gear-id') && args[args.indexOf('--gear-id') + 1] !== 'twelfth-gear')) {
    process.stderr.write('Only the canonical twelfth-gear ID is supported by this entrypoint.\n');
    return 2;
  }
  try {
    const result = await resolveCurrent(githubReader(), 'twelfth-gear', args.includes('--include-source'));
    process.stdout.write(JSON.stringify(result, null, 2) + '\n');
    return result.status === 'UPSTREAM_CURRENT_SOURCE_VERIFIED' ? 0 : 3;
  } catch(e) {
    const status = e instanceof SourceError ? e.status : 'UPSTREAM_UNAVAILABLE';
    process.stderr.write(JSON.stringify({ status, detail: e.message, mutation_performed: false }) + '\n');
    return 3;
  }
}
module.exports = { SourceError, resolveCurrent, assertSha, assertPath, gitBlobSha, decodeGitHubContent, githubReader, main };
if (require.main === module) main(process.argv.slice(2)).then(code => { process.exitCode = code; });
