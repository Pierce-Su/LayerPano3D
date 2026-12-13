import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import native_batch as b
import native_compact as r
import fault_continuation as f
import capacity_continuation as c
from test_fault_continuation import FaultTests


class CapacityTests(unittest.TestCase):
    def setUp(self):
        FaultTests.setUp(self)
        # Keep the original fault fixture's scientific rows, but give the next
        # boundary its real first pending index0627.
        mapping=dict(zip(self.pending[6:],range(627,650)))
        for rows in (self.rows,self.old['scenes']):
            for row in rows:
                if row['index'] in mapping:
                    row['index']=mapping[row['index']]
                    row['identity']['sample']['index']=row['index']
                    row['scene']=str(self.root/'LayerPano3D/photorealistic'/('index_%04d'%row['index']))
                    row['native_identity']=b.digest(row['identity'])
        self.pending=[mapping.get(i,i) for i in self.pending]
        self.original=b.digest(self.old)
        self.mock.stop();self.mock=patch.object(f,'ORIGINAL_IDENTITY',self.original)
        self.mock.start();self.addCleanup(self.mock.stop)
        self.state['identity']=self.original
        self.archive['exit']['identity']=self.original
        self.plan['resume_identity']=self.original
        self.plan['fault_continuation']['pending']=self.pending
        # Real retained diagnostic/failed tree checks, not mocked in gate tests.
        failed=self.root/'LayerPano3D/photorealistic/index_0568';failed.mkdir(parents=True)
        (failed/'evidence').write_bytes(b'failed partial stays')
        self.archive['failed_files']=r.n.inventory(failed)
        result=self.root/'diagnostic.json';b.save(result,dict(retained_ids=[],historical_unchanged=True))
        self.archive['diagnostic']=dict(result_path=str(result),hashes={str(result):r.n.sha(result)})
        FaultTests.bind(self)
        self.prior=copy.deepcopy(self.plan);self.pred=b.digest(self.prior)
        pin=patch.object(c,'PREDECESSOR',self.pred);pin.start();self.addCleanup(pin.stop)
        self.completed=self.complete+self.pending[:6];self.remaining=self.pending[6:]
        self.paused=dict(identity=self.pred,pid=999999999,status='paused',reason='space',safe_boundary=True,
                         index=627,stage='gs',completed=self.completed,pending=self.remaining,
                         failed=self.prior['fault_continuation']['failed'])
        self.terminal=dict(identity=self.pred,pid=self.paused['pid'],exit=75)
        b.save(self.root/'state.json',self.paused);b.save(self.root/'control/prior-exit.json',self.terminal)
        controls={}
        for row in self.rows:
            count=8 if row['index'] in self.completed else (5 if row['index']==627 else 0)
            scene=Path(row['scene'])
            for i in range(count):
                p=r.stage_path(scene,i);(p/'payload').mkdir(parents=True)
                (p/'payload/file').write_bytes(b'original')
                identity=self.original if row['index'] in self.complete else self.pred
                b.save(p/'receipt.json',dict(stage=r.n.STAGES[i],identity=identity,exit=0,files=r.n.inventory(p/'payload')))
                controls[str((p/'receipt.json').relative_to(self.root))]=r.n.sha(p/'receipt.json')
            if row['index'] in self.completed:
                b.save(scene/'complete.json',dict(index=row['index'],identity=identity))
                controls[str((scene/'complete.json').relative_to(self.root))]=r.n.sha(scene/'complete.json')
        self.ca=dict(plan=self.prior,state=self.paused,exit=self.terminal,retained_controls=controls,
                     pending_stage_prefix={'627':list(r.n.STAGES[:5])},offload_manifests={'5':'a'*64},predecessor_exit='control/prior-exit.json')
        ap=self.root/'control/capacity-archive.json';b.save(ap,self.ca)
        self.cp=copy.deepcopy(self.prior);self.cp['historical_fault']=self.cp.pop('fault_continuation')
        self.cp.update(resume_identity=self.pred,predecessor_exit=self.ca['predecessor_exit'],
                       offload_remote=dict(transport='boundary-snapshot'),offload_manifests=self.ca['offload_manifests'],
                       capacity_continuation=dict(archive=str(ap),archive_sha256=r.n.sha(ap),
                                                 completed=self.completed,pending=self.remaining,failed=self.paused['failed']))
        self.identity=b.digest(self.cp)
        offloaded=Path(next(row['scene'] for row in self.rows if row['index']==5))/'.storage'
        offloaded.mkdir();(offloaded/'offload.json').write_text('{}')

    def test_partition_and_actual_retained_gate(self):
        self.assertEqual(c.gate(self.root,self.cp,self.identity),(self.completed,self.remaining))
        self.assertEqual(f.load(self.root/'state.json'),self.paused)
        self.assertFalse(list((self.root/'control').glob('boundary-launch-*')))

    def test_wrong_predecessor_exit_fault_and_source_recipe_rejected(self):
        for change in [lambda p:p.update(resume_identity='wrong'),
                       lambda p:p['scenes'][0]['identity'].update(source_sha256='wrong'),
                       lambda p:p.update(reserve_bytes=1),
                       lambda p:p['capacity_continuation']['failed'].append(dict(index=627,reason=f.REASON)),
                       lambda p:p.update(fault_continuation=self.prior['fault_continuation'])]:
            plan=copy.deepcopy(self.cp);change(plan)
            with self.assertRaises(RuntimeError):c.partition(plan,self.ca)
        bad=copy.deepcopy(self.ca);bad['exit']['exit']=1
        with self.assertRaises(RuntimeError):c.partition(self.cp,bad)

    def test_original_failure_bytes_still_enforced(self):
        (self.root/'LayerPano3D/photorealistic/index_0568/evidence').write_bytes(b'changed')
        with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)

    def test_changed_receipt_and_source_rejected(self):
        p=Path(self.rows[-1]['source']);p.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)
        p.write_bytes(b'original')
        receipt=r.stage_path(Path(self.rows[0]['scene']),0)/'receipt.json';receipt.write_text('{}')
        with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)

    def test_unexpected_partial_preserved_no_model(self):
        scene=Path(next(row['scene'] for row in self.rows if row['index']==627))
        partial=scene/'.stage_7_gs.partial-retained';partial.mkdir();(partial/'job.json').write_text('{}')
        with patch.object(b,'run_model') as model:
            with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)
            model.assert_not_called()
        self.assertEqual((partial/'job.json').read_text(),'{}')

    def test_live_changed_state_gpu_failclosed(self):
        b.save(self.root/'state.json',dict(self.paused,pid=1))
        with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)
        b.save(self.root/'state.json',self.paused)
        with patch.object(c.subprocess,'check_output',return_value='123'):
            with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)

    def test_completed_and_failed_not_dispatched_exact23(self):
        calls=[]
        def stage(scene,i,row,plan,identity):calls.append((row['index'],i));return False
        with patch.object(r,'run_stage',side_effect=stage),patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            self.assertEqual(r.execute(self.cp,self.identity),0)
        self.assertEqual(calls,[(index,i) for index in self.remaining for i in range(8)])
        state=f.load(self.root/'state.json')
        self.assertEqual(len(state['completed']),67);self.assertEqual(state['pending'],[])
        self.assertEqual(state['failed'],self.paused['failed'])
        self.assertEqual(state['status'],'completed-with-method-failure')

    def test_preexisting0627_stages_skip_before_gs_no_copy(self):
        row=next(row for row in self.rows if row['index']==627)
        with patch.object(b,'run_model') as model:
            for i in range(5):self.assertFalse(r.run_stage(Path(row['scene']),i,row,self.cp,self.identity))
            model.assert_not_called()
        with patch.object(b,'admission',side_effect=b.SpacePause({})),patch.object(r,'prepare') as prepare,patch.object(b,'run_model') as model:
            with self.assertRaises(b.SpacePause):r.run_stage(Path(row['scene']),5,row,self.cp,self.identity)
            prepare.assert_not_called();model.assert_not_called()

    def test_new_fault_not_exempted(self):
        with patch.object(r,'run_stage',side_effect=RuntimeError('new fault')),patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            with self.assertRaises(RuntimeError):r.execute(self.cp,self.identity)
        state=f.load(self.root/'state.json');self.assertEqual(state['status'],'failed')
        self.assertEqual(state['completed'],self.completed);self.assertEqual(state['pending'],self.remaining)

    def test_capacity_pause_preserves_accounting(self):
        with patch.object(b,'admission',side_effect=b.SpacePause({})),patch.object(b,'run_model') as model,patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            self.assertEqual(r.execute(self.cp,self.identity),75);model.assert_not_called()
        state=f.load(self.root/'state.json');self.assertTrue(state['safe_boundary'])
        self.assertEqual(state['pending'],self.remaining);self.assertEqual(state['completed'],self.completed)

    def test_catalog_before_successor_and_after_mixed0627_receipts(self):
        pp=self.root/'control/new-plan.json';b.save(pp,self.cp)
        self.assertEqual(c.catalog(self.root,pp,self.identity)['completed'],self.completed)
        state=dict(self.paused,identity=self.identity,status='running')
        b.save(self.root/'state.json',state)
        self.assertEqual(c.catalog(self.root,pp,self.identity)['completed'],self.completed)
        row=next(row for row in self.rows if row['index']==627);scene=Path(row['scene'])
        for i in range(5,8):
            p=r.stage_path(scene,i);p.mkdir();b.save(p/'receipt.json',dict(stage=r.n.STAGES[i],identity=self.identity,exit=0))
        b.save(scene/'complete.json',dict(index=627,identity=self.identity))
        state.update(completed=self.completed+[627],pending=self.remaining[1:]);b.save(self.root/'state.json',state)
        self.assertEqual(c.catalog(self.root,pp,self.identity)['completed'],state['completed'])
        b.save(r.stage_path(scene,0)/'receipt.json',dict(stage=r.n.STAGES[0],identity='wrong',exit=0))
        with self.assertRaises(RuntimeError):c.catalog(self.root,pp,self.identity)

    def test_archive_sha_changed_rejected(self):
        Path(self.cp['capacity_continuation']['archive']).write_text('{}')
        with self.assertRaises(RuntimeError):c.gate(self.root,self.cp,self.identity)

if __name__=='__main__':unittest.main()
