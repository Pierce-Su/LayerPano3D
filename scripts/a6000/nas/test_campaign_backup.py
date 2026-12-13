import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import campaign_backup as c
from deploy_campaign_backup import files

class CampaignTests(unittest.TestCase):
    def fixture(self,root):
        (root/'control').mkdir()
        scenes=[]
        for i in (3,5,14):
            p=root/'LayerPano3D/photorealistic'/('index_%04d'%i)
            p.mkdir(parents=True)
            (p/'complete.json').write_text(json.dumps(dict(index=i,identity=c.IDENTITY)))
            scenes.append(dict(index=i,scene=str(p)))
        (root/'control/compact-plan.json').write_text(json.dumps(dict(scenes=scenes,parent_identity='old')))
        (root/'state.json').write_text(json.dumps(dict(identity=c.IDENTITY,completed=[3,5],status='running')))
        return scenes
    def test_completed_only_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            self.assertEqual(c.catalog(root)['completed'],[3,5])
            state=json.loads((root/'state.json').read_text());state['identity']='other'
            (root/'state.json').write_text(json.dumps(state))
            with self.assertRaises(AssertionError):c.catalog(root)
    def test_partial_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);scenes=self.fixture(root)
            (Path(scenes[1]['scene'])/'.stage_5_sr.partial-bad').mkdir()
            with self.assertRaises(AssertionError):c.catalog(root)
    def test_no_freeze_active_or_previously_verified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            for i in (3,14,-1,'5'):
                with self.assertRaises(AssertionError):c.freeze(root,i,root)
    def test_derived_transport_exact_scope_and_settings(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            text=files()['direct_pull.py']
            (root/'transport.py').write_text(text)
            (root/'endpoint.json').write_text(json.dumps(dict(instance_id=65255216,alias='vast-instance-65255216',port='123',user='root',host='example')))
            (root/'settings.json').write_text(json.dumps(dict(scene=5,key_path=c.KEY)))
            spec=importlib.util.spec_from_file_location('campaign_transport_test',root/'transport.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
            argv=m.ssh_argv(root)
            self.assertIn(str(Path.home()/c.KEY),argv)
            self.assertIn('StrictHostKeyChecking=yes',argv)
            self.assertEqual(argv[-1],'layerpano-pull-v1')
            class Pipe(io.BytesIO):
                def close(self):pass
            class Proc:
                stdin=Pipe()
            with patch.object(m.subprocess,'Popen',return_value=Proc()):
                m.request(root,'pull',[0],None)
                self.assertEqual(json.loads(Proc.stdin.getvalue()),dict(mode='pull',indices=[0],scene=5))
    def test_freeze_creates_manifest_parent_and_reuses_frozen_inventory(self):
        import sys
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            batch=Path(d)/'batch';batch.mkdir();self.fixture(batch)
            root=Path(d)/'reader';root.mkdir()
            module=SimpleNamespace(plan=lambda scene:dict(receipts={str(i):'hash' for i in range(8)},entries=[]))
            with patch.dict(sys.modules,{'compact_storage':module}):
                entries=c.freeze(root,5,batch)
                self.assertTrue((root/'scenes/index_0005/manifest.json').is_file())
                self.assertEqual(len(entries),1)
                self.assertEqual(c.freeze(root,5,batch),entries)
    def test_worker_automatically_advances_two_scenes(self):
        import hashlib
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name in ('direct_pull.py','nas_stream.py','endpoint.json','known_hosts'):
                (root/name).write_text('fixture')
            calls=[]
            def query(root,req):
                if req['mode']=='catalog':return dict(completed=[3,5,14],total=3,status='completed')
                calls.append(req['scene']);return []
            def transfer(argv,**kwargs):
                scene=Path(argv[1]).parent
                c.save(scene/'result.json',dict(status='verified',all_destination_size_sha256=True,all_source_stable_sha256=True,manifest_sha256=hashlib.sha256(c.encode([])).hexdigest()))
                c.save(scene/'exit.json',dict(exit=0))
                return SimpleNamespace(returncode=0)
            with patch.object(c,'query',side_effect=query),patch.object(c.subprocess,'run',side_effect=transfer):
                c.worker(root)
            self.assertEqual(calls,[5,14])
            self.assertEqual(json.loads((root/'queue-exit.json').read_text())['verified'],[5,14])
            for i in (5,14):
                scene=root/'scenes'/('index_%04d'%i)
                self.assertTrue(json.loads((scene/'acceptance.json').read_text())['independent_destination_readback'])
                self.assertFalse(json.loads((scene/'cleanup-candidates.json').read_text())['approved_for_deletion'])
    def test_monitor_fault_and_gpu_unconditional(self):
        import campaign_watchdog as w
        data=dict(owner_argv='python campaign_backup.py worker',state=dict(status='transferring',updated_utc='2026-12-13T14:00:00+00:00'),progress=[])
        self.assertFalse(w.classify(data,1797170401)['alert'])
        self.assertTrue(w.classify(data,1797171400)['stalled'])
        data['exit']={'exit':1}
        self.assertTrue(w.classify(data,1797170401)['alert'])
        with patch.object(w,'check',side_effect=RuntimeError('private-output')),patch.object(w.runpy,'run_path') as gpu,patch('sys.stdout',new_callable=io.StringIO) as out:
            w.main()
            gpu.assert_called_once()
            self.assertNotIn('private-output',out.getvalue())
            self.assertIn('UNKNOWN',out.getvalue())
    def test_source_rejects_shell(self):
        with patch.dict(os.environ,{'SSH_ORIGINAL_COMMAND':'sh'}):
            with self.assertRaises(AssertionError):c.serve(Path('.'))

if __name__=='__main__':unittest.main(verbosity=2)
