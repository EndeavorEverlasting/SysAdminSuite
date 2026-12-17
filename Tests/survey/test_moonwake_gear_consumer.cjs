'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { SourceError, resolveCurrent, gitBlobSha, assertPath } = require('../../harness/api/sas_moonwake_gear_consumer.cjs');
const HEAD = 'a'.repeat(40);
const BASE = 'harness/contracts/gear-channel-registry.v1.json';
const SKILL = 'skills/twelfth-gear/SKILL.md';
const LIFE = 'harness/contracts/twelfth-gear-lifecycle.v1.json';
const registry = () => ({ schema_version: 'moonwake.gear-channel-registry/v1', default_channel: 'current',
  skills: { 'twelfth-gear': { aliases: ['12th gear'], channels: { current: {
    skill_id: 'twelfth-gear', admission: 'SOURCE_IN_TREE_CANDIDATE_NATIVE',
    canonical_source: SKILL, lifecycle_contract: LIFE, candidate_banner_required: false,
  } } } } });
const contract = () => ({ id: 'twelfth-gear', release: '0.4.0-candidate', stage_order: ['RECOVERY', 'GOVERNANCE', 'TRUST'] });
function file(path, content) { const body = typeof content === 'string' ? content : JSON.stringify(content);
  return { type: 'file', path, encoding: 'base64', sha: gitBlobSha(body), content: Buffer.from(body).toString('base64') }; }
function reader(r=registry(),c=contract(), options={}) {
  let observed = [];
  const files = { [BASE]: file(BASE, r), [SKILL]: file(SKILL, '# Twelfth Gear source'), [LIFE]: file(LIFE, c) };
  return { observed, async head() { return options.head || HEAD; }, async file(path,sha) { observed.push([path,sha]);
    if(options.missing === path) throw new Error('offline');
    return options.corrupt === path ? {...files[path], sha:'b'.repeat(40)} : files[path]; } };
}
test('current upstream source is pinned to one observed main SHA with no native-execution claim',async()=>{
  const r=reader(); const x=await resolveCurrent(r);
  assert.equal(x.status,'UPSTREAM_CURRENT_SOURCE_VERIFIED');
  assert.equal(x.upstream_main_sha,HEAD);
  assert.equal(x.inherited_stage_count,3);
  assert.equal(x.native_execution,'NOT_ATTESTED'); assert.equal(x.mutation_performed,false);
  assert.equal(x.physical_power_effects,'FORBIDDEN_WITHOUT_SEPARATE_OPERATOR_APPROVAL');
  assert.equal(x.skill_source,undefined);
  assert.deepEqual(r.observed,[[BASE,HEAD],[SKILL,HEAD],[LIFE,HEAD]]);
});
test('include-source exposes actual upstream instructions only by explicit request',async()=>{
  const x=await resolveCurrent(reader(), 'twelfth-gear', true);
  assert.match(x.skill_source,/Twelfth Gear/); assert.deepEqual(x.lifecycle_contract.stage_order,contract().stage_order);
});
test('candidate-only registry yields unadmitted and never reads candidate source',async()=>{
  const r=registry(); r.skills['twelfth-gear'].channels={current:null,candidate:{skill_id:'twelfth-gear'}};
  const client=reader(r); const x=await resolveCurrent(client);
  assert.equal(x.status,'UPSTREAM_GEAR_NOT_ADMITTED'); assert.equal(client.observed.length,1);
});
test('missing current gear returns unadmitted without substitution',async()=>{
  const r=registry(); delete r.skills['twelfth-gear'];
  assert.equal((await resolveCurrent(reader(r))).status,'UPSTREAM_GEAR_NOT_ADMITTED');
});
test('invalid GitHub head fails source validation',async()=>{
  await assert.rejects(resolveCurrent(reader(registry(),contract(),{head:'wrong'})),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('tampered registry blob cannot be accepted',async()=>{
  await assert.rejects(resolveCurrent(reader(registry(),contract(),{corrupt:BASE})),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('tampered skill blob cannot be accepted',async()=>{
  await assert.rejects(resolveCurrent(reader(registry(),contract(),{corrupt:SKILL})),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('tampered lifecycle blob cannot be accepted',async()=>{
  await assert.rejects(resolveCurrent(reader(registry(),contract(),{corrupt:LIFE})),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('cannot import arbitrary path from upstream registry',async()=>{
  const r=registry(); r.skills['twelfth-gear'].channels.current.canonical_source='../../evil';
  await assert.rejects(resolveCurrent(reader(r)),e=>e.status==='UPSTREAM_SOURCE_INVALID');
  assert.throws(()=>assertPath('skills/../secret'),SourceError);
});
test('cannot pass a mismatched named Gear or an unregistered candidate banner',async()=>{
  const r=registry();r.skills['twelfth-gear'].channels.current.skill_id='eleventh-gear';
  await assert.rejects(resolveCurrent(reader(r)),e=>e.status==='UPSTREAM_SOURCE_INVALID');
  const x=registry();x.skills['twelfth-gear'].channels.current.candidate_banner_required=true;
  await assert.rejects(resolveCurrent(reader(x)),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('malformed lifecycle identity, order or duplicate stage is rejected',async()=>{
  for(const c of [{id:'eleventh-gear',stage_order:['X']},{id:'twelfth-gear',stage_order:[]},
    {id:'twelfth-gear',stage_order:['X','X']}])
    await assert.rejects(resolveCurrent(reader(registry(),c)),e=>e.status==='UPSTREAM_SOURCE_INVALID');
});
test('cannot turn provider outage into no-history or candidate admission',async()=>{
  await assert.rejects(resolveCurrent(reader(registry(),contract(),{missing:BASE})));
});
test('consumer has no powercfg, shutdown, schedule, firmware, write or stage-execution capability',()=>{
  const fs=require('node:fs'); const source=fs.readFileSync(require.resolve('../../harness/api/sas_moonwake_gear_consumer.cjs'),'utf8');
  assert.doesNotMatch(source,/\b(?:spawn|execFile|execSync|writeFile|powershell|powercfg|Register-ScheduledTask|shutdown\.exe|Set-ItemProperty)\s*\(/i);
  assert.doesNotMatch(source,/stageExecutor\s*\(|runStage\s*\(/i);
});
