import copy,json,unittest
from pathlib import Path
from unittest.mock import patch
import native_batch as b
import native_compact as r
import capacity_continuation as cap
import serial_capacity as s
from test_capacity_continuation import CapacityTests


class SerialTests(unittest.TestCase):
    def setUp(self):
        CapacityTests.setUp(self)
        self.old=copy.deepcopy(self.cp)
        # Fixture advances0627 successfully; next index0628 stands for0647.
        self.old['offload_remote'].update(namespace='ssh://white/nas',nonce='old',launch_id='old',snapshot='old')
        row=next(row for row in self.rows if row['index']==627)
        r.c.migrate(Path(row['scene']))
        pointer=Path(row['scene'])/'storage-index.json'
        self.ca['retained_controls'][str(pointer.relative_to(self.root))]=r.n.sha(pointer)
        b.save(Path(self.old['capacity_continuation']['archive']),self.ca)
        self.old['capacity_continuation']['archive_sha256']=r.n.sha(self.old['capacity_continuation']['archive'])
        self.old_id=b.digest(self.old)
        for i in range(5,8):
            p=r.stage_path(Path(row['scene']),i);(p/'payload').mkdir(parents=True)
            (p/'payload/file').write_bytes(b'original')
            b.save(p/'receipt.json',dict(stage=r.n.STAGES[i],identity=self.old_id,exit=0,files=r.n.inventory(p/'payload')))
        b.save(Path(row['scene'])/'complete.json',dict(index=627,identity=self.old_id))
        r.c.migrate(Path(row['scene']))
        self.sc=self.completed+[627];self.sp=self.remaining[1:]
        row=next(row for row in self.rows if row['index']==self.sp[0])
        for i in range(5):
            p=r.stage_path(Path(row['scene']),i);(p/'payload').mkdir(parents=True)
            (p/'payload/file').write_bytes(b'original')
            b.save(p/'receipt.json',dict(stage=r.n.STAGES[i],identity=self.old_id,exit=0,files=r.n.inventory(p/'payload')))
        state=dict(self.paused,identity=self.old_id,index=self.sp[0],completed=self.sc,pending=self.sp)
        terminal=dict(identity=self.old_id,pid=state['pid'],exit=75)
        b.save(self.root/'state.json',state);b.save(self.root/'control/next-exit.json',terminal)
        controls={str(p.relative_to(self.root)):r.n.sha(p) for p in self.root.glob('LayerPano3D/photorealistic/index_*/**/*.json') if 'payload' not in p.parts}
        self.sa=dict(plan=self.old,state=state,exit=terminal,retained_controls=controls,
                     pending_stage_prefix={str(self.sp[0]):list(r.n.STAGES[:5])},
                     offload_manifests={'5':'a'*64,'14':'b'*64},predecessor_exit='control/next-exit.json')
        ap=self.root/'control/serial-archive.json';b.save(ap,self.sa)
        self.cp=copy.deepcopy(self.old)
        self.cp.update(resume_identity=self.old_id,predecessor_exit=self.sa['predecessor_exit'],offload_manifests=self.sa['offload_manifests'],
                       offload_remote=dict(transport='boundary-snapshot',namespace='ssh://white/nas',nonce='new',launch_id='new',snapshot='new'),
                       capacity_continuation=dict(schema=s.SCHEMA,archive=str(ap),archive_sha256=r.n.sha(ap),completed=self.sc,pending=self.sp,failed=state['failed']))
        self.identity=b.digest(self.cp)
        storage=Path(next(row['scene'] for row in self.rows if row['index']==14))/'.storage'
        storage.mkdir();(storage/'offload.json').write_text('{}')

    def test_real_gate_45_failed22_and_no_marker_mutation(self):
        self.assertEqual(cap.gate(self.root,self.cp,self.identity),(self.sc,self.sp))
        self.assertEqual(cap.load(self.root/'state.json'),self.sa['state'])
        self.assertFalse(list((self.root/'control').glob('boundary-launch-*')))
        self.assertIn(self.old_id,cap.allowed_identities(self.cp,self.identity))
        self.assertIn(self.original,cap.allowed_identities(self.cp,self.identity))

    def test_reject_changed_partition_recipe_pins_nonce_exit(self):
        changes=[lambda p:p.update(resume_identity='wrong'),lambda p:p.update(reserve_bytes=1),
                 lambda p:p['offload_manifests'].update({'5':'c'*64}),
                 lambda p:p['offload_remote'].update(nonce='old'),
                 lambda p:p['offload_remote'].update(launch_id='old'),
                 lambda p:p['offload_remote'].update(snapshot='old'),
                 lambda p:p['capacity_continuation']['failed'].append(dict(index=627,reason='fake'))]
        for change in changes:
            plan=copy.deepcopy(self.cp);change(plan)
            with self.assertRaises(RuntimeError):cap.partition(plan,self.sa)
        for k,v in [('exit',1),('identity','wrong'),('pid',123)]:
            archive=copy.deepcopy(self.sa);archive['exit'][k]=v
            with self.assertRaises(RuntimeError):cap.partition(self.cp,archive)

    def test_pending_or_failed_cannot_be_offload_candidate(self):
        for index in (568,self.sp[0]):
            plan=copy.deepcopy(self.cp);archive=copy.deepcopy(self.sa)
            plan['offload_manifests'][str(index)]='c'*64;archive['offload_manifests']=plan['offload_manifests']
            with self.assertRaises(RuntimeError):cap.partition(plan,archive)

    def test_actual_failed_tree_and_retained_receipts_enforced(self):
        failed=self.root/'LayerPano3D/photorealistic/index_0568/evidence'
        failed.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):cap.gate(self.root,self.cp,self.identity)
        failed.write_bytes(b'failed partial stays')
        row=next(row for row in self.rows if row['index']==627)
        (Path(row['scene'])/'complete.json').write_text('{}')
        with self.assertRaises(RuntimeError):cap.gate(self.root,self.cp,self.identity)

    def test_partial_no_replay_and_state_mismatch(self):
        scene=Path(next(row['scene'] for row in self.rows if row['index']==self.sp[0]))
        p=scene/'.stage_7_gs.partial-unexpected';p.mkdir();(p/'job.json').write_text('{}')
        with patch.object(b,'run_model') as model:
            with self.assertRaises(RuntimeError):cap.gate(self.root,self.cp,self.identity)
            model.assert_not_called()
        self.assertTrue(p.exists())

    def test_dispatch_only22_and_no_new_failure_exception(self):
        calls=[]
        with patch.object(r,'run_stage',side_effect=lambda scene,i,row,plan,identity:calls.append((row['index'],i)) or False),patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            self.assertEqual(r.execute(self.cp,self.identity),0)
        self.assertEqual(calls,[(index,i) for index in self.sp for i in range(8)])
        state=cap.load(self.root/'state.json');self.assertEqual(len(state['completed']),67)
        self.assertEqual(state['failed'],self.sa['state']['failed']);self.assertEqual(state['status'],'completed-with-method-failure')

    def test_pause_before_copy_or_model_and_preserve_stages(self):
        row=next(row for row in self.rows if row['index']==self.sp[0])
        with patch.object(b,'run_model') as model:
            for i in range(5):self.assertFalse(r.run_stage(Path(row['scene']),i,row,self.cp,self.identity))
            model.assert_not_called()
        with patch.object(b,'admission',side_effect=b.SpacePause({})),patch.object(b,'run_model') as model,patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            self.assertEqual(r.execute(self.cp,self.identity),75);model.assert_not_called()
        state=cap.load(self.root/'state.json');self.assertEqual(state['pending'],self.sp);self.assertTrue(state['safe_boundary'])

    def test_real_catalog_before_launch_after_mixed_completion(self):
        self.assertEqual(cap.catalog_data(self.root,self.cp,self.identity,self.sa)['completed'],self.sc)
        state=dict(self.sa['state'],identity=self.identity,status='running')
        b.save(self.root/'state.json',state)
        self.assertEqual(cap.catalog_data(self.root,self.cp,self.identity,self.sa)['completed'],self.sc)
        row=next(row for row in self.rows if row['index']==self.sp[0]);scene=Path(row['scene'])
        for i in range(5,8):
            p=r.stage_path(scene,i);p.mkdir();b.save(p/'receipt.json',dict(stage=r.n.STAGES[i],identity=self.identity,exit=0))
        b.save(scene/'complete.json',dict(index=row['index'],identity=self.identity))
        state.update(completed=self.sc+[row['index']],pending=self.sp[1:]);b.save(self.root/'state.json',state)
        self.assertEqual(cap.catalog_data(self.root,self.cp,self.identity,self.sa)['completed'],state['completed'])
        receipt=r.stage_path(scene,0)/'receipt.json';before=receipt.read_bytes()
        receipt.write_text('{}')
        with self.assertRaises(RuntimeError):cap.catalog_data(self.root,self.cp,self.identity,self.sa)
        receipt.write_bytes(before)
        receipt=r.stage_path(scene,7)/'receipt.json';value=json.loads(receipt.read_text());value['identity']=self.old_id;b.save(receipt,value)
        with self.assertRaises(RuntimeError):cap.catalog_data(self.root,self.cp,self.identity,self.sa)

    def test_in_memory_proposal_needs_no_installed_archive(self):
        plan=copy.deepcopy(self.cp)
        plan['capacity_continuation']['archive']=str(self.root/'not-installed/archive.json')
        self.assertEqual(cap.preflight(self.root,plan,self.sa),(self.sc,self.sp))
        self.assertFalse(Path(plan['capacity_continuation']['archive']).exists())

    def test_actual_migration_pointer_superseded_only_by_pinned_current_bytes(self):
        rel=next(k for k in self.ca['retained_controls'] if k.endswith('index_0627/storage-index.json'))
        self.assertNotEqual(self.ca['retained_controls'][rel],self.sa['retained_controls'][rel])
        self.assertEqual(cap.preflight(self.root,self.cp,self.sa),(self.sc,self.sp))
        bad=copy.deepcopy(self.sa);bad['retained_controls'][rel]='0'*64
        with self.assertRaises(RuntimeError):s.verify_controls(self.root,self.ca,bad)
        path=self.root/rel;original=path.read_bytes();path.write_text('{}')
        with self.assertRaises(RuntimeError):cap.preflight(self.root,self.cp,self.sa)
        path.write_bytes(original)

    def test_new_fault_failclosed(self):
        with patch.object(r,'run_stage',side_effect=RuntimeError('new fault')),patch('offload_storage.verify_completed',return_value={}),patch('offload_boundary.gate',return_value=self.cp['offload_remote']):
            with self.assertRaises(RuntimeError):r.execute(self.cp,self.identity)
        state=cap.load(self.root/'state.json');self.assertEqual(state['status'],'failed');self.assertEqual(state['failed'],self.sa['state']['failed'])

if __name__=='__main__':unittest.main()
