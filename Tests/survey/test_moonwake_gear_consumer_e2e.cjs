'use strict';
// Real Node child-process integration with fake, explicitly synthetic provider.
// Proves the repo-owned entrypoint emits machine-readable classifications,
// without contacting GitHub or claiming a real Gear/native/Windows effect.
const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const cli = path.resolve(__dirname, '../../harness/api/sas_moonwake_gear_consumer.cjs');

test('CLI help enters without GitHub connectivity or Windows mutation', () => {
  const result = spawnSync(process.execPath, [cli, '--help'], { encoding: 'utf8', timeout: 5000 });
  assert.equal(result.status, 0);
  assert.match(result.stdout, /read-only/);
  assert.equal(result.stderr, '');
});
test('CLI refuses out-of-scope options before contacting provider', () => {
  const result = spawnSync(process.execPath, [cli, '--run-powercfg'], { encoding: 'utf8', timeout: 5000 });
  assert.equal(result.status, 2);
  assert.match(result.stderr, /Only the canonical/);
});
test('source observer crosses a real Node child process and emits typed offline fixture result', () => {
  const child = String.raw`
    const lib=require(${JSON.stringify(cli)});
    const HEAD='b'.repeat(40), root='harness/contracts/gear-channel-registry.v1.json';
    const SKILL='skills/twelfth-gear/SKILL.md', LIFE='harness/contracts/twelfth-gear-lifecycle.v1.json';
    const registry={schema_version:'moonwake.gear-channel-registry/v1',default_channel:'current',skills:{'twelfth-gear':{channels:{current:{skill_id:'twelfth-gear',admission:'SOURCE_IN_TREE_CANDIDATE_NATIVE',canonical_source:SKILL,lifecycle_contract:LIFE,candidate_banner_required:false}}}}};
    const raw=(path,s)=>{const body=typeof s==='string'?s:JSON.stringify(s);return {type:'file',path,encoding:'base64',sha:lib.gitBlobSha(body),content:Buffer.from(body).toString('base64')}};
    const files={[root]:raw(root,registry),[SKILL]:raw(SKILL,'# owned by MoonWake'),[LIFE]:raw(LIFE,{id:'twelfth-gear',stage_order:['FIRST','SECOND'],release:'fixture'})};
    lib.resolveCurrent({async head(){return HEAD},async file(p,sha){if(sha!==HEAD)throw Error('wrong SHA');return files[p]}})
      .then(x=>process.stdout.write(JSON.stringify({...x,fixture_only:true})+'\n'))
      .catch(e=>{process.stderr.write(e.message);process.exitCode=2});`;
  const r = spawnSync(process.execPath, ['-e',child], { encoding: 'utf8', timeout: 5000 });
  assert.equal(r.status, 0, r.stderr);
  const result = JSON.parse(r.stdout);
  assert.equal(result.status, 'UPSTREAM_CURRENT_SOURCE_VERIFIED');
  assert.equal(result.fixture_only, true);
  assert.equal(result.upstream_main_sha, 'b'.repeat(40));
  assert.equal(result.mutation_performed, false);
  assert.equal(result.native_execution, 'NOT_ATTESTED');
  assert.equal(result.physical_power_effects, 'FORBIDDEN_WITHOUT_SEPARATE_OPERATOR_APPROVAL');
});
