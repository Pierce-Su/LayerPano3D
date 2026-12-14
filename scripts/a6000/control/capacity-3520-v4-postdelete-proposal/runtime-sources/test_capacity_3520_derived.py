import copy,json,time,unittest
from unittest.mock import patch
import compact_storage as c
import capacity_3520_derived as d
import capacity_3520_window as w
import offload_boundary as b
from test_capacity_3520_window import WindowTests


class DerivedTests(WindowTests):
    # Inherit window regressions as well as explicit derived-proof cases.
    def setUp(self):
        super().setUp()
        self.parent=self.snapshot()
        self.pp=self.root/'parent.json';c.save(self.pp,self.parent)
        self.candidate=self.root/'candidate.json';self.ledger=self.root/'ledger.jsonl'
        files=[dict(source=str(self.root/f'absent-{i}'),bytes=124106941107 if i==0 else 0)
               for i in range(7074)]
        c.save(self.candidate,dict(files=files))
        self.ledger.write_text(''.join(json.dumps(dict(action=a,entry=e))+'\n'
                                       for e in files for a in ('intent','deleted')))
        for name,value in [('PARENT_ID',self.request['plan_identity']),('PARENT_SHA',c.sha(self.pp)),
                           ('LEDGER_SHA',c.sha(self.ledger)),('CANDIDATE_SHA',c.sha(self.candidate))]:
            p=patch.object(d,name,value);p.start();self.addCleanup(p.stop)
        self.binding=dict(schema=d.SCHEMA,status='ALREADY_EXECUTED',parent_identity=d.PARENT_ID,
            snapshot=str(self.pp),snapshot_sha256=d.PARENT_SHA,ledger=str(self.ledger),
            ledger_sha256=d.LEDGER_SHA,candidate=str(self.candidate),candidate_sha256=d.CANDIDATE_SHA)
        request=dict(self.request,nonce='d'*64,launch_id='e'*64,plan_identity='f'*64)
        self.expected=dict(request,parent_proof=self.binding)
        envelope=dict(self.parent,request=request,proof_lineage=self.binding)
        self.derived=w.stability(envelope,self.server)

    def check_derived(self,snapshot=None,expected=None,now=None):
        return b.validate(snapshot or self.derived,expected or self.expected,'f'*64,self.pins,now)

    def test_derived_real_final_stat_preserves_fullhash_and_expiry(self):
        self.check_derived()
        self.assertEqual(self.derived['request']['issued'],self.parent['request']['issued'])
        self.assertEqual(self.derived['finished'],self.parent['finished'])
        self.assertEqual(self.derived['responses'],self.parent['responses'])
        self.assertEqual(d.load(self.binding),self.parent)

    def test_derived_no_renewal(self):
        for key in ('issued','expires'):
            bad=copy.deepcopy(self.derived);bad['request'][key]+=1
            with self.assertRaises(RuntimeError):self.check_derived(bad)
        with self.assertRaises(RuntimeError):self.check_derived(now=self.request['expires']+1)

    def test_derived_no_changed_payload_or_hash_time(self):
        for key,value in [('finished',self.parent['finished']+.1),('responses',{}),('stat_identities',{})]:
            bad=copy.deepcopy(self.derived);bad[key]=value
            with self.assertRaises(RuntimeError):self.check_derived(bad)

    def test_derived_requires_fresh_stat_and_parent_pin(self):
        bad=copy.deepcopy(self.derived);bad['stability']=self.parent['stability']
        with self.assertRaises(RuntimeError):self.check_derived(bad)
        self.pp.write_text('{}')
        with self.assertRaises(RuntimeError):self.check_derived()

    def test_derived_ledger_candidate_and_absence_required(self):
        original=self.ledger.read_bytes();self.ledger.write_bytes(original+b'\n')
        with self.assertRaises(RuntimeError):self.check_derived()
        self.ledger.write_bytes(original)
        (self.root/'absent-0').write_bytes(b'present')
        with self.assertRaises(RuntimeError):self.check_derived()

    def test_derived_unpinned_lineage_and_cleanup_forbidden(self):
        with self.assertRaises(RuntimeError):self.check_derived(expected=self.derived['request'])
        with self.assertRaises(RuntimeError):d.forbid_cleanup()


if __name__=='__main__':unittest.main()
