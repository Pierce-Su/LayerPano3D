"""Offline CPU fixtures. No remote access, credentials, live paths or GPU."""
import copy
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import time
from typing import Any
import unittest
from unittest.mock import patch
import successor as s
from nas_stream import receive, send, encode, digest


class Recovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.parent = self.base/'parent'; self.parent.mkdir()
        self.root = self.base/'successor'; self.root.mkdir()
        self.dest = self.base/'dest'; self.dest.mkdir()
        self.source = self.base/'source'; self.source.mkdir()
        self.plan = dict(original_root=str(self.parent), successor_root=str(self.root), destination_root=str(self.dest),
                         source_identity='identity', total=68, verified=[5,14], prior_verified=[3],
                         failed=[dict(index=568,reason='method_failed/no_retained_foreground')], first_scene=920,
                         original_files={}, protected_partials=[], expected_first_files=2, expected_first_bytes=8,
                         expected_published_files=1,expected_missing_files=1,expected_missing_bytes=4, attempt_name='attempt-001')
        self.plan['scene_indices'] = sorted([3,5,14,568,920] + list(range(1000,1063)))
        (self.parent/'writer.lock').touch()
        self.put(self.parent/'queue-state.json', dict(status='failed',verified=[5,14]))
        self.put(self.parent/'queue-exit.json',dict(exit=1,error='original failure'))
        self.put(self.parent/'queue-owner.json',dict(pid=999999999))
        for i in [5,14]:
            entries=[dict(source='/immutable/file',destination_relative='photorealistic/index_%04d/file'%i,bytes=4,sha256='0'*64)]
            receipt=dict(status='verified',index=i,files=1,bytes=4,manifest_sha256=s.mh(entries),
                         independent_destination_readback=True,source_verified=True,all_destination_size_sha256=True,all_source_stable_sha256=True)
            d=self.parent/'scenes'/('index_%04d'%i)
            for n,v in [('manifest.json',entries),('acceptance.json',receipt),('result.json',receipt),('exit.json',dict(exit=0))]:self.put(d/n,v)
        self.entries=[]
        for n,data in [('a',b'aaaa'),('b',b'bbbb')]:
            src=self.source/n;src.write_bytes(data)
            self.entries.append(dict(source=str(src),destination_relative='photorealistic/index_0920/'+n,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        self.put(self.parent/'scenes/index_0920/manifest.json',self.entries)
        self.put(self.parent/'settings.json',dict(key_path='.ssh/original-campaign'))
        for name in ['direct_pull.py','nas_stream.py','endpoint.json','known_hosts']:(self.parent/name).write_text('fixture '+name)
        for e in self.entries[:1]:
            p=self.dest/e['destination_relative'];p.parent.mkdir(parents=True);p.write_bytes(Path(e['source']).read_bytes())
        self.oldpartial=self.dest/'photorealistic/index_0920/.b.relay-partial-old';self.oldpartial.write_bytes(b'bb')
        self.plan['protected_partials']=[dict(path=str(self.oldpartial),bytes=2,sha256=digest(self.oldpartial))]
        self.repin()
        self.before={str(p):p.read_bytes() for p in self.parent.rglob('*') if p.is_file()}

    def put(self,p,v):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v))

    def repin(self):
        self.plan['original_files']={str(p.relative_to(self.parent)):dict(bytes=p.stat().st_size,sha256=digest(p)) for p in self.parent.rglob('*') if p.is_file() and p.name!='writer.lock'}

    def verify(self,root,request):
        self.assertEqual(request['mode'],'verify')
        for e in self.entries:self.assertEqual(digest(Path(e['source'])),e['sha256'])
        return dict(verified=len(self.entries),manifest_sha256=s.mh(self.entries))

    def transfer(self,attempt):
        entries=s.load(attempt/'manifest.json');selection=s.destinations(self.plan,920,entries)
        missing=[entries[i] for i in selection['missing']]
        stream=io.BytesIO();send(missing,stream);stream.seek(0)
        receive(stream,str(self.dest),s.mh(missing),lambda e:None)
        self.put(attempt/'result.json',dict(status='verified',all_destination_size_sha256=True,
            all_source_stable_sha256=True,files=len(entries),bytes=sum(e['bytes'] for e in entries),
            manifest_sha256=s.mh(entries),existing_verified_files=len(selection['existing']),missing_transferred_bytes=selection['missing_bytes']))
        self.put(attempt/'exit.json',dict(exit=0))

    def one(self,query=None,transfer=None):
        s.one_scene(self.plan,self.root,920,self.entries,query_fn=query or self.verify,transfer_fn=transfer or self.transfer)

    def catalog(self) -> dict[str, Any]:
        done=[3,5,14,920];failed=self.plan['failed'];pending=[i for i in range(1000,1063)]
        return dict(identity='identity',total=68,completed=done,failed=failed,pending=pending,status='running')

    def test_real_missing_only_transfer_and_parent_preserved(self):
        a=self.dest/self.entries[0]['destination_relative'];before=a.stat().st_ino
        self.one()
        self.assertEqual(a.stat().st_ino,before)
        self.assertEqual(self.oldpartial.read_bytes(),b'bb')
        self.assertEqual(self.before,{str(p):p.read_bytes() for p in self.parent.rglob('*') if p.is_file()})
        acceptance=s.load(self.root/'scenes/index_0920/acceptance.json');self.assertTrue(acceptance['source_stable_sha256'])
        selection=s.load(self.root/'scenes/index_0920/selection-before.json');self.assertEqual(selection['missing'],[1])

    def test_original_all_receipt_lineages(self):self.assertEqual(len(s.original_checks(self.plan)),2)
    def test_changed_parent_pin_fails(self):
        (self.parent/'known_hosts').write_text('changed')
        with self.assertRaisesRegex(RuntimeError,'pin changed'):s.original_checks(self.plan)
    def test_changed_partial_fails(self):
        self.oldpartial.write_bytes(b'XX')
        with self.assertRaisesRegex(RuntimeError,'partial changed'):s.original_checks(self.plan)
    def test_bad_receipt_binding_fails_even_repinned(self):
        p=self.parent/'scenes/index_0005/acceptance.json';v=s.load(p);v['manifest_sha256']='bad';self.put(p,v);self.repin()
        with self.assertRaisesRegex(RuntimeError,'manifest binding'):s.original_checks(self.plan)
    def test_bad_receipt_counts(self):
        p=self.parent/'scenes/index_0005/result.json';v=s.load(p);v['bytes']=5;self.put(p,v);self.repin()
        with self.assertRaisesRegex(RuntimeError,'receipt counts'):s.original_checks(self.plan)
    def test_bad_inherited_verification(self):
        p=self.parent/'scenes/index_0005/result.json';v=s.load(p);v['all_source_stable_sha256']=False;self.put(p,v);self.repin()
        with self.assertRaisesRegex(RuntimeError,'missing verification'):s.original_checks(self.plan)
    def test_lock_same_inode_contention(self):
        with s.sole_writer(self.plan):
            with self.assertRaises(BlockingIOError):
                with s.sole_writer(self.plan):self.fail('second writer')
    def test_live_parent_pid_fails(self):
        self.put(self.parent/'queue-owner.json',dict(pid=os.getpid()));self.repin()
        with self.assertRaisesRegex(RuntimeError,'PID still present'):s.original_checks(self.plan)
    def test_live_orphan_ssh_pid_fails(self):
        self.put(self.parent/'scenes/index_0920/ssh-process-0.json',dict(pid=os.getpid()));self.repin()
        with self.assertRaisesRegex(RuntimeError,'PID still present'):s.original_checks(self.plan)
    def test_original_failed_not_accepted(self):
        self.put(self.parent/'scenes/index_0920/result.json',dict(status='verified'));self.repin()
        with self.assertRaisesRegex(RuntimeError,'unexpectedly accepted'):s.original_checks(self.plan)
    def test_destination_collision_no_transfer(self):
        (self.dest/self.entries[0]['destination_relative']).write_bytes(b'XXXX')
        with self.assertRaisesRegex(RuntimeError,'destination collision'):self.one()
        self.assertFalse((self.root/'scenes').exists())
    def test_changed_source_no_attempt(self):
        Path(self.entries[1]['source']).write_bytes(b'XXXX')
        with self.assertRaises(AssertionError):self.one()
        self.assertFalse((self.root/'scenes').exists())
    def test_source_manifest_binding_fails(self):
        with self.assertRaisesRegex(RuntimeError,'source verify binding'):
            self.one(query=lambda *a:dict(verified=2,manifest_sha256='changed'))
    def test_first_frozen_manifest_changed(self):
        self.entries[1]['sha256']='1'*64
        with self.assertRaisesRegex(RuntimeError,'manifest changed'):self.one()
    def test_first_pathset_changed(self):
        p=self.dest/self.entries[1]['destination_relative'];p.write_bytes(b'bbbb')
        with self.assertRaisesRegex(RuntimeError,'pathset changed'):self.one()
    def test_no_overwrite_attempt_failure(self):
        d=self.root/'scenes/index_0920/attempt-001';d.mkdir(parents=True);self.put(d/'exit.json',dict(exit=1))
        before=(d/'exit.json').read_bytes()
        with self.assertRaises(FileExistsError):self.one()
        self.assertEqual((d/'exit.json').read_bytes(),before)
    def test_transfer_exception_leaves_unaccepted(self):
        def fail(a):self.put(a/'exit.json',dict(exit=1));raise RuntimeError('truncated')
        with self.assertRaisesRegex(RuntimeError,'truncated'):self.one(transfer=fail)
        self.assertFalse((self.root/'scenes/index_0920/acceptance.json').exists())
        self.assertEqual(self.oldpartial.read_bytes(),b'bb')
    def test_post_transfer_source_mismatch_no_acceptance(self):
        count=[]
        def q(*a):
            count.append(1)
            if len(count)>1:raise RuntimeError('source changed')
            return self.verify(*a)
        with self.assertRaisesRegex(RuntimeError,'source changed'):self.one(query=q)
        self.assertFalse((self.root/'scenes/index_0920/acceptance.json').exists())
    def test_duplicate_paths_fails(self):
        with self.assertRaisesRegex(RuntimeError,'path collision'):s.destinations(self.plan,920,[self.entries[0]]*2)
    def test_traversal_fails(self):
        with self.assertRaises(RuntimeError):s.relative(self.dest,'a/../../escape')
    def test_symlink_fails(self):
        (self.dest/'photorealistic/link').symlink_to(self.source,target_is_directory=True)
        e=copy.deepcopy(self.entries[0]);e['destination_relative']='photorealistic/index_0920/../../link/a'
        with self.assertRaises(RuntimeError):s.destinations(self.plan,920,[e])
    def test_running_accounting(self):self.assertFalse(s.catalog_check(self.plan,self.catalog(),[5,14]))
    def test_identity_changed(self):
        c=self.catalog();c['identity']='changed'
        with self.assertRaisesRegex(RuntimeError,'identity'):s.catalog_check(self.plan,c,[5,14])
    def test_missing_0568_failure(self):
        c=self.catalog();c['failed']=[]
        with self.assertRaisesRegex(RuntimeError,'failure accounting'):s.catalog_check(self.plan,c,[5,14])
    def test_overlap(self):
        c=self.catalog();c['pending'][0]=920
        with self.assertRaisesRegex(RuntimeError,'overlapping'):s.catalog_check(self.plan,c,[5,14])
    def test_premature_terminal(self):
        c=self.catalog();c['status']='completed-with-method-failure'
        with self.assertRaisesRegex(RuntimeError,'premature terminal'):s.catalog_check(self.plan,c,[5,14])
    def test_0568_terminal_accounting_not_all_success(self):
        c=self.catalog();c['completed']+=c['pending'];c['pending']=[];c['status']='completed-with-method-failure'
        self.assertEqual(len(c['completed']),67);self.assertTrue(s.catalog_check(self.plan,c,[5,14]))
    def test_accepted_scene_vanished(self):
        c=self.catalog();c['completed'][1]=6
        with self.assertRaisesRegex(RuntimeError,'scene set changed'):s.catalog_check(self.plan,c,[5,14])
    def test_write_once_preserves_failure(self):
        p=self.root/'exit.json';s.write_once(p,dict(exit=1))
        with self.assertRaises(FileExistsError):s.write_once(p,dict(exit=0))
        self.assertEqual(s.load(p)['exit'],1)
    def test_approval_absent(self):
        plan=self.root/'plan.json';approval=self.root/'approval.json';self.put(plan,self.plan);self.put(approval,dict(approved_for_deployment=False))
        with self.assertRaisesRegex(RuntimeError,'approval'):s.authorize(self.root,plan,approval)
    def test_worker_terminal_exit_is_not_all_success(self):
        c=self.catalog();c['completed']=[3,5,14];c['pending']=[]
        p=copy.deepcopy(self.plan);p['total']=4
        p['scene_indices']=[3,5,14,568]
        with patch.object(s,'authorize',return_value=p),patch.object(s,'query',return_value=c):
            c['total']=4;c['status']='completed-with-method-failure'
            self.put(self.root/'plan.json',p)
            s.worker(self.root,self.root/'plan.json',self.root/'approval.json')
        outcome=s.load(self.root/'queue-exit.json');self.assertEqual(outcome['exit'],0);self.assertFalse(outcome['all_success']);self.assertEqual(outcome['failed'][0]['index'],568)
        with patch.object(s,'authorize',return_value=p):
            with self.assertRaisesRegex(RuntimeError,'already used'):s.worker(self.root,self.root/'plan.json',self.root/'approval.json')

    def test_observer_exact_owner_and_terminal_accounting(self):
        import observe
        self.put(self.root/'plan.json',self.plan)
        self.put(self.root/'binding.json',dict(plan_sha256=digest(self.root/'plan.json'),pid=os.getpid(),process_prefix=(Path('/proc')/str(os.getpid())/'cmdline').read_bytes().replace(b'\0',b' ').decode()))
        self.put(self.root/'queue-owner.json',dict(pid=os.getpid(),started_utc=s.utc()))
        self.put(self.root/'queue-state.json',dict(status='waiting-completed-scene',verified=[5,14],updated_utc=s.utc()))
        self.assertTrue(observe.observe(self.root/'plan.json',self.root/'binding.json')['owner_matches_binding'])
        self.put(self.root/'queue-exit.json',dict(exit=0,all_success=True,failed=self.plan['failed']))
        with self.assertRaisesRegex(RuntimeError,'method-failure accounting'):observe.observe(self.root/'plan.json',self.root/'binding.json')

    def test_observer_wrong_pid_fails_closed(self):
        import observe
        self.put(self.root/'plan.json',self.plan)
        self.put(self.root/'binding.json',dict(plan_sha256=digest(self.root/'plan.json'),pid=99999999))
        self.put(self.root/'queue-owner.json',dict(pid=os.getpid()))
        with self.assertRaisesRegex(RuntimeError,'PID changed'):observe.observe(self.root/'plan.json',self.root/'binding.json')

    def test_approval_changed_plan_and_runtime_fail_closed(self):
        plan=self.root/'plan.json';approval=self.root/'approval.json';self.put(plan,self.plan)
        self.put(approval,dict(approved_for_deployment=True,plan_sha256='changed'))
        with self.assertRaisesRegex(RuntimeError,'approval'):s.authorize(self.root,plan,approval)
        for n in ['successor.py','direct_pull.py','nas_stream.py','observe.py']:(self.root/n).write_text('fixture')
        self.put(approval,dict(approved_for_deployment=True,plan_sha256=digest(plan),runtime_hashes={n:digest(self.root/n) for n in ['successor.py','direct_pull.py','nas_stream.py','observe.py']}))
        (self.root/'observe.py').write_text('changed')
        with self.assertRaisesRegex(RuntimeError,'runtime code changed'):s.authorize(self.root,plan,approval)

    def test_exact_campaign_set_not_just_count(self):
        c=self.catalog();c['pending'][0]=99999
        with self.assertRaisesRegex(RuntimeError,'scene set changed'):s.catalog_check(self.plan,c,[5,14])

    def test_empty_manifest_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'empty manifest'):s.destinations(self.plan,920,[])

    def test_actual_pinned_pull_driver_missing_only(self):
        attempt=self.root/'actual-driver';attempt.mkdir()
        self.put(attempt/'manifest.json',self.entries);self.put(attempt/'settings.json',dict(connections=2))
        calls=attempt/'calls.jsonl'
        def request(root,mode,indices,err):
            with calls.open('a') as out:out.write(json.dumps(dict(mode=mode,indices=indices))+'\n')
            return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--fixture-source',str(attempt/'manifest.json'),mode,json.dumps(indices)],stdout=subprocess.PIPE,stderr=err)
        original_safe=s.direct.safe_path
        def safe(p):
            return self.dest if str(p)=='/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D' else original_safe(p)
        with patch.object(s.direct,'request',side_effect=request),patch.object(s.direct,'safe_path',side_effect=safe),patch.object(s.direct,'ssh_argv',return_value=['OFFLINE-CPU-FIXTURE']):
            s.direct.pull(attempt)
        records=[json.loads(x) for x in calls.read_text().splitlines()]
        self.assertEqual([x['indices'] for x in records if x['mode']=='pull'],[[1]])
        self.assertEqual([x['indices'] for x in records if x['mode']=='verify'],[[0,1]])
        self.assertTrue(s.load(attempt/'result.json')['all_source_stable_sha256'])
        self.assertEqual(s.load(attempt/'result.json')['existing_verified_files'],1)
        self.assertEqual(self.oldpartial.read_bytes(),b'bb')
        self.assertEqual(self.before,{str(p):p.read_bytes() for p in self.parent.rglob('*') if p.is_file()})

    def test_supervisor_death_retains_original_lock_until_transfer_exit(self):
        attempt=self.root/'lock-driver';attempt.mkdir()
        ready=self.base/'ready';release=self.base/'release';finished=self.base/'finished'
        # Only local fixture subprocesses; none touch live PIDs or remote machines.
        (attempt/'direct_pull.py').write_text('from pathlib import Path\nimport time\n'+
            'Path('+repr(str(ready))+').touch()\n'+
            'deadline=time.monotonic()+10\n'+
            'while not Path('+repr(str(release))+').exists() and time.monotonic()<deadline: time.sleep(.01)\n'+
            'Path('+repr(str(finished))+').touch()\n')
        supervisor=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--fixture-supervisor',str(self.parent),str(attempt),str(ready)])
        try:
            self.assertEqual(supervisor.wait(timeout=5),0)
            self.assertTrue(ready.exists())
            with self.assertRaises(BlockingIOError):
                with s.sole_writer(self.plan):self.fail('orphan transfer released original lock')
        finally:
            release.touch()
            supervisor.wait(timeout=12)
        deadline=time.monotonic()+5
        while True:
            try:
                with s.sole_writer(self.plan):break
            except BlockingIOError:
                if time.monotonic()>deadline:raise
                time.sleep(.01)
        self.assertTrue(finished.exists())


if __name__=='__main__':
    if sys.argv[1:2]==['--fixture-source']:
        entries=s.load(Path(sys.argv[2]));mode=sys.argv[3];indices=json.loads(sys.argv[4]);selected=[entries[i] for i in indices]
        if mode=='pull':send(selected,sys.stdout.buffer)
        else:
            for e in selected:s.require(digest(Path(e['source']))==e['sha256'],'fixture source mismatch')
            print(json.dumps(dict(verified=len(selected),manifest_sha256=s.mh(selected))))
    elif sys.argv[1:2]==['--fixture-supervisor']:
        import threading
        parent,attempt,ready=map(Path,sys.argv[2:])
        def exit_after_child_ready():
            deadline=time.monotonic()+5
            while not ready.exists() and time.monotonic()<deadline:time.sleep(.01)
            os._exit(0 if ready.exists() else 2)
        with s.sole_writer(dict(original_root=str(parent))) as lock:
            threading.Thread(target=exit_after_child_ready,daemon=True).start()
            s.transfer(attempt,lock.fileno())
    else:unittest.main()
