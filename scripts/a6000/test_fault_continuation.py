import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_batch as b
import native_compact as r
import fault_continuation as f


class FaultTests(unittest.TestCase):
    def setUp(self):
        gpu = patch.object(f.subprocess,'check_output',return_value='');gpu.start();self.addCleanup(gpu.stop)
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); (self.root/'control').mkdir()
        self.complete = list(range(38)); self.pending = list(range(587,616))
        ids = self.complete+[568]+self.pending
        self.rows=[]
        for i in ids:
            source=self.root/('input%d.png'%i);source.write_bytes(b'original')
            ident=dict(sample=dict(index=i,scene_type='outdoor'),source_sha256=r.n.sha(source),
                       repo_head='old',diff_sha256='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',runner_sha256='runner')
            self.rows.append(dict(index=i,source=str(source),scene=str(self.root/'LayerPano3D/photorealistic'/('index_%04d'%i)),identity=ident,native_identity=b.digest(ident),commands=[]))
        self.old=dict(scenes=copy.deepcopy(self.rows),parent_identity='original',output=str(self.root),
                      reserve_bytes=10_000_000_000,growth_bytes={s:1024 for s in r.n.STAGES},monitor_seconds=1)
        self.original=b.digest(self.old)
        self.mock=patch.object(f,'ORIGINAL_IDENTITY',self.original);self.mock.start();self.addCleanup(self.mock.stop)
        self.state=dict(completed=self.complete,identity=self.original,pid=999999999,
                        status='failed',index=568,stage='autolayering',error=f.ORIGINAL_ERROR)
        self.archive=dict(plan=self.old,state=self.state,exit=dict(exit=1,identity=self.original,pid=self.state['pid']),
                          controls={},failed_files={},completed_controls={},diagnostic={})
        for row in self.rows:
            if row['index'] in self.pending:
                row['identity']['repo_head']='new';row['native_identity']=b.digest(row['identity'])
        self.archive['successor_rows']=self.rows
        self.plan=dict(self.old,scenes=self.rows,repo_head='new',resume_identity=self.original,
                       code_sha256={'scripts/a6000/native_pilot.py':'runner'},
                       fault_continuation=dict(completed=self.complete,pending=self.pending,failed=[dict(index=568,reason=f.REASON)]))
        b.save(self.root/'state.json',self.state)

    def bind(self):
        path=self.root/'control/archive.json';b.save(path,self.archive)
        self.plan['fault_continuation'].update(archive=str(path),archive_sha256=r.n.sha(path))

    def test_exact_partition(self):
        self.assertEqual(f.partition(self.plan,self.archive),(self.complete,self.pending))

    def test_unapproved_failure_rejected(self):
        self.plan['fault_continuation']['failed'].append(dict(index=587,reason=f.REASON))
        with self.assertRaises(RuntimeError):f.partition(self.plan,self.archive)

    def test_changed_source_recipe_rejected(self):
        for key in ['source_sha256','sample']:
            plan=copy.deepcopy(self.plan);archive=copy.deepcopy(self.archive)
            row=plan['scenes'][-1];row['identity'][key]='changed'
            archive['successor_rows']=plan['scenes']
            with self.assertRaises(RuntimeError):f.partition(plan,archive)

    def test_wrong_parent_and_exit75_rejected(self):
        for target,key,value in [(self.plan,'resume_identity','wrong'),(self.archive['exit'],'exit',75)]:
            old=target[key];target[key]=value
            with self.assertRaises(RuntimeError):f.partition(self.plan,self.archive)
            target[key]=old

    def test_stale_runtime_native_identity_rejected(self):
        self.plan['scenes'][-1]['native_identity']='old-digest'
        with self.assertRaises(RuntimeError):f.partition(self.plan,self.archive)

    def test_unknown_additional_scene_rejected(self):
        self.plan['scenes'].append(copy.deepcopy(self.rows[-1]))
        with self.assertRaises(RuntimeError):f.partition(self.plan,self.archive)

    def test_partition_order_rejected(self):
        self.plan['fault_continuation']['pending']=list(reversed(self.pending))
        with self.assertRaises(RuntimeError):f.partition(self.plan,self.archive)

    def test_archive_hash_failclosed(self):
        self.bind();(self.root/'control/archive.json').write_text('{}')
        with self.assertRaises(RuntimeError):f.read_archive(self.plan)

    def test_gate_pending_partial_never_overwritten(self):
        self.bind();scene=Path(self.rows[-1]['scene']);scene.mkdir(parents=True)
        marker=scene/'.stage_2_panodepth.partial-failed';marker.mkdir();(marker/'job.json').write_text('{}')
        with patch.object(f,'verify_retained'),patch.object(r.b,'run_model') as model:
            with self.assertRaises(RuntimeError):f.gate(self.root,self.plan,'current')
            model.assert_not_called()
        self.assertEqual((marker/'job.json').read_text(),'{}')
        self.assertEqual(f.load(self.root/'state.json'),self.state)

    def test_single_launch_intent_and_original_fault_preserved(self):
        self.bind()
        with patch.object(f,'verify_retained'):
            self.assertEqual(f.gate(self.root,self.plan,'current'),(self.complete,self.pending))
            with self.assertRaises(FileExistsError):f.gate(self.root,self.plan,'current')
        self.assertEqual(f.load(self.root/'state.json'),self.state)

    def test_completed_failed_not_dispatched_exact29(self):
        self.bind();calls=[]
        def stage(scene,i,row,plan,identity):calls.append((row['index'],i));return False
        with patch.object(f,'verify_retained'),patch.object(r,'run_stage',side_effect=stage):
            self.assertEqual(r.execute(self.plan,'current'),0)
        self.assertEqual(calls,[(index,i) for index in self.pending for i in range(8)])
        state=f.load(self.root/'state.json')
        self.assertEqual(state['completed'],self.complete+self.pending)
        self.assertEqual(state['failed'],[dict(index=568,reason=f.REASON)])
        self.assertEqual(state['pending'],[])
        self.assertEqual(state['status'],'completed-with-method-failure')
        self.assertFalse(Path(self.rows[38]['scene']).exists())

    def test_new_fault_stops_no_auto_skip(self):
        self.bind()
        with patch.object(f,'verify_retained'),patch.object(r,'run_stage',side_effect=RuntimeError('new failure')) as stage:
            with self.assertRaises(RuntimeError):r.execute(self.plan,'current')
        self.assertEqual(stage.call_count,1)
        state=f.load(self.root/'state.json');self.assertEqual(state['status'],'failed')
        self.assertEqual(state['completed'],self.complete)

    def test_capacity_pause_keeps_aggregate_and_no_model(self):
        self.bind()
        with patch.object(f,'verify_retained'),patch.object(b,'admission',side_effect=b.SpacePause({})),patch.object(b,'run_model') as model,patch.object(r,'prepare') as prepare:
            self.assertEqual(r.execute(self.plan,'current'),75)
            model.assert_not_called();prepare.assert_not_called()
        state=f.load(self.root/'state.json');self.assertTrue(state['safe_boundary'])
        self.assertEqual(state['completed'],self.complete);self.assertEqual(state['pending'],self.pending)

    def test_catalog_old_new_excludes_failed(self):
        self.bind()
        for row in self.rows[:38]:
            p=Path(row['scene']);p.mkdir(parents=True);b.save(p/'complete.json',dict(index=row['index'],identity=self.original))
            for i,stage in enumerate(r.n.STAGES):
                dest=r.stage_path(p,i);dest.mkdir();b.save(dest/'receipt.json',dict(identity=self.original,stage=stage,exit=0))
        path=self.root/'control/successor.json';b.save(path,self.plan);identity=b.digest(self.plan)
        data=f.catalog(self.root,path,identity);self.assertEqual(data['completed'],self.complete)
        state=dict(self.state,identity=identity,failed=self.plan['fault_continuation']['failed'],status='running')
        b.save(self.root/'state.json',state)
        self.assertEqual(f.catalog(self.root,path,identity)['completed'],self.complete)
        next_row=self.rows[39];scene=Path(next_row['scene']);scene.mkdir(parents=True)
        b.save(scene/'complete.json',dict(index=next_row['index'],identity=identity))
        for i,stage in enumerate(r.n.STAGES):
            dest=r.stage_path(scene,i);dest.mkdir();b.save(dest/'receipt.json',dict(identity=identity,stage=stage,exit=0))
        state['completed']=self.complete+[next_row['index']];b.save(self.root/'state.json',state)
        self.assertEqual(f.catalog(self.root,path,identity)['completed'],state['completed'])
        bad=r.stage_path(scene,0)/'receipt.json';b.save(bad,dict(identity='unapproved',stage='panodepth',exit=0))
        with self.assertRaises(RuntimeError):f.catalog(self.root,path,identity)
        state['completed']=self.complete+[568];b.save(self.root/'state.json',state)
        with self.assertRaises(RuntimeError):f.catalog(self.root,path,identity)

    def test_gpu_contention_refuses_before_launch(self):
        self.bind()
        with patch.object(f,'verify_retained'),patch.object(f.subprocess,'check_output',return_value='1234\n'):
            with self.assertRaises(RuntimeError):f.gate(self.root,self.plan,'current')
        self.assertFalse(list((self.root/'control').glob('fault-launch-intent-*')))

    def test_failed_historical_bytes_are_enforced(self):
        failed=self.root/'LayerPano3D/photorealistic/index_0568';failed.mkdir(parents=True)
        (failed/'retained').write_bytes(b'original')
        self.archive['failed_files']=r.n.inventory(failed)
        result=self.root/'result.json';b.save(result,dict(retained_ids=[],historical_unchanged=True))
        self.archive['diagnostic']=dict(result_path=str(result),hashes={str(result):r.n.sha(result)})
        f.verify_retained(self.plan,self.archive)
        (failed/'retained').write_bytes(b'changed')
        with self.assertRaises(RuntimeError):f.verify_retained(self.plan,self.archive)

if __name__=='__main__':unittest.main()
