import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

MOD = Path(__file__).resolve().parents[2]/'harness/api/sas_bluetooth_dispatch_adapter.py'
spec=importlib.util.spec_from_file_location('sas_dispatch_adapter',MOD)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def payload():
    return {'schema':mod.SCHEMA,
            'source':{'privacy':'LOCAL_PRIVATE','proof_ceiling':'TRANSCRIPT_ONLY',
                      'records':39,'sha256':'a'*64},
            'dispatch':[{'id':k,'owner_repo':'SysAdminSuite','owner_issue':v,
                         'gate':mod.EXPECTED_GATES[k],
                         'action':'generic verified source task',
                         'status':'READY_FOR_OWNER_RECONCILIATION_NOT_EXECUTED'}
                        for k,v in mod.CASE_OWNER.items()] +
                        [{'id':k,'owner_repo':'Moonwake','owner_issue':v,
                          'gate':'INDEPENDENT_WITNESS_REQUIRED' if k=='CAUSAL_PROVENANCE' else 'SOURCE_ONLY',
                          'action':'generic verified source task',
                          'status':'READY_FOR_OWNER_RECONCILIATION_NOT_EXECUTED'}
                          for k,v in mod.FOREIGN_ISSUES.items()]}


class DispatchAdapterTests(unittest.TestCase):
    def test_sas_lanes_route_exact_owners(self):
        plan=mod.consume(payload())
        self.assertEqual([t['owner_issue'] for t in plan['tasks']],[580,581,582,590])
        self.assertEqual(plan['next_safe_host_command'],['SasBluetooth.cmd','capabilities'])
        self.assertFalse(plan['runtime_executed'])

    def test_untrusted_host_effect_never_granted(self):
        self.assertTrue(all(x['host_mutation_authority']=='NONE' for x in mod.consume(payload())['tasks']))

    def test_refuse_wrong_issue(self):
        data=payload();data['dispatch'][0]['owner_issue']=999
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_injected_command(self):
        data=payload();data['dispatch'][0]['command']='remove-all'
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_replay(self):
        data=payload();data['dispatch'].append(dict(data['dispatch'][0]))
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_implicit_approval(self):
        data=payload();data['dispatch'][1]['gate']='APPROVED'
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_missing_lane(self):
        data=payload();del data['dispatch'][3]
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_missing_cross_repo_lane(self):
        data=payload();data['dispatch']=data['dispatch'][:-1]
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_refuse_untrusted_foreign(self):
        data=payload();data['dispatch'].append({**data['dispatch'][0], 'id':'FAKE','owner_repo':'Moonwake'})
        with self.assertRaises(mod.ConsumerError):mod.consume(data)

    def test_probing_never_on_linux(self):
        run=Mock(side_effect=AssertionError('must not run'))
        self.assertEqual(mod.probe_capabilities(runner=run,os_name='posix')['status'],'HOST_UNAVAILABLE')
        run.assert_not_called()

    def test_native_read_only_argv(self):
        sha='a'*40
        replies=iter([
            Mock(returncode=0,stdout=json.dumps({'candidate_classification':'CANONICAL_DEVELOPMENT'})),
            Mock(returncode=0,stdout=''),
            Mock(returncode=0,stdout='main\n'),
            Mock(returncode=0,stdout='https://github.com/EndeavorEverlasting/SysAdminSuite.git\n'),
            Mock(returncode=0,stdout='ref: refs/heads/main\tHEAD\n'+sha+'\tHEAD\n'),
            Mock(returncode=0,stdout=sha+'\n'),
            Mock(returncode=0,stdout='private inventory'),
        ])
        run=Mock(side_effect=lambda *a,**kw:next(replies))
        resolver=mod.ROOT/'scripts/Resolve-SasCanonicalDevelopmentPath.ps1'
        self.assertTrue((mod.ROOT/'SasBluetooth.cmd').is_file())
        self.assertTrue(resolver.is_file())
        r=mod.probe_capabilities(runner=run,os_name='nt')
        self.assertTrue(r['runtime_executed'])
        self.assertNotIn('private inventory',json.dumps(r))
        self.assertEqual(run.call_args_list[-1].args[0][-1],'capabilities')
        self.assertEqual(run.call_count,7)
        self.assertTrue(all(not call.kwargs['shell'] for call in run.call_args_list))


    def test_stale_remote_or_dirty_checkout_blocks_probe(self):
        sha='b'*40
        examples=[
            [Mock(returncode=0,stdout=json.dumps({'candidate_classification':'CANONICAL_DEVELOPMENT'})),
             Mock(returncode=0,stdout=' M scripts/SasBluetooth.ps1')],
            [Mock(returncode=0,stdout=json.dumps({'candidate_classification':'CANONICAL_DEVELOPMENT'})),
             Mock(returncode=0,stdout=''),Mock(returncode=0,stdout='main\n'),
             Mock(returncode=0,stdout='https://github.com/EndeavorEverlasting/SysAdminSuite.git\n'),
             Mock(returncode=0,stdout='ref: refs/heads/main\tHEAD\n'+sha+'\tHEAD\n'),
             Mock(returncode=0,stdout='a'*40+'\n')],
            [Mock(returncode=0,stdout=json.dumps({'candidate_classification':'NONCANONICAL'}))],
        ]
        for replies in examples:
            runner=Mock(side_effect=iter(replies))
            result=mod.probe_capabilities(runner=runner,os_name='nt')
            self.assertEqual(result['status'],'CHECKOUT_FRESHNESS_NOT_VERIFIED')
            self.assertFalse(result['runtime_executed'])
            self.assertFalse(any(c.args[0][-1]=='capabilities' for c in runner.call_args_list))

    def test_no_remote_currentness_when_offline(self):
        replies=iter([
            Mock(returncode=0,stdout=json.dumps({'candidate_classification':'CANONICAL_DEVELOPMENT'})),
            Mock(returncode=0,stdout=''),Mock(returncode=0,stdout='main\n'),
            Mock(returncode=0,stdout='https://github.com/EndeavorEverlasting/SysAdminSuite.git\n'),
            Mock(returncode=128,stdout=''),
        ])
        runner=Mock(side_effect=lambda *a,**kw:next(replies))
        self.assertEqual(mod.probe_capabilities(runner=runner,os_name='nt')['status'],
                         'CHECKOUT_FRESHNESS_NOT_VERIFIED')

    def test_git_instead_of_local_mirror_rejected_before_remote_probe(self):
        # Git may rewrite a raw approved origin using url.*.insteadOf.
        for effective_url in ('file:///tmp/offline-bare.git',
                              'C:/local/git-cache/SysAdminSuite.git',
                              'https://evil.test/EndeavorEverlasting/SysAdminSuite.git'):
            replies=iter([
                Mock(returncode=0,stdout=json.dumps({'candidate_classification':'CANONICAL_DEVELOPMENT'})),
                Mock(returncode=0,stdout=''),
                Mock(returncode=0,stdout='main\n'),
                Mock(returncode=0,stdout=effective_url+'\n'),
            ])
            runner=Mock(side_effect=lambda *a,**kw:next(replies))
            with self.subTest(effective_url=effective_url):
                result=mod.probe_capabilities(runner=runner,os_name='nt')
            self.assertEqual(result['status'],'CHECKOUT_FRESHNESS_NOT_VERIFIED')
            self.assertFalse(result['runtime_executed'])
            self.assertEqual(runner.call_count,4)
            self.assertFalse(any(c.args[0][-1]=='capabilities' for c in runner.call_args_list))

    def test_not_a_task_runner_or_pairing(self):
        plan=mod.consume(payload())
        self.assertNotIn('pair',plan['next_safe_host_command'])
        self.assertNotIn('remove',plan['next_safe_host_command'])

    def test_cli_nonwindows_plan(self):
        with tempfile.TemporaryDirectory() as dir:
            source=Path(dir)/'receipt.json';source.write_text(json.dumps(payload()))
            self.assertEqual(mod.main(['--receipt',str(source)]),0)
            self.assertEqual(mod.main(['--receipt',str(source),'--probe-capabilities']),0)

if __name__=='__main__':unittest.main()
