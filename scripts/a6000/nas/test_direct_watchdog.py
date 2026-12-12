import copy,unittest
from direct_watchdog import classify
class MonitorTests(unittest.TestCase):
 def data(self):return {'owner.json':{'live_argv':'/usr/bin/python3 direct_pull.py pull','started_utc':'2026-12-12T13:00:00+00:00'},'progress_age_seconds':3,'received_bytes':100}
 def test_live(self):self.assertFalse(classify(self.data())['alert'])
 def test_terminal(self):
  for rc in [0,1]:
   d=self.data();d['exit.json']={'exit':rc};self.assertTrue(classify(d)['alert'])
 def test_lost(self):
  d=self.data();d['owner.json']['live_argv']=None;self.assertTrue(classify(d)['alert'])
 def test_stall(self):
  d=self.data();d['progress_age_seconds']=601;self.assertTrue(classify(d)['alert'])
 def accepted(self):
  d=self.data();d['owner.json']['live_argv']=None;d['exit.json']={'exit':0}
  d['result.json']={'status':'verified','files':1189,'bytes':14252966985,'all_destination_size_sha256':True,'all_source_stable_sha256':True,'manifest_sha256':'61053dbb76e600a18502ccdbf6988c3a06cbe600d7435f75e2638369e38169a3'}
  d['backup-acceptance.json']={'all_relativepath_size_sha256_equal':True,'task_publickey_revoked':True,'revocation_independent_readback_verified':True,'other_authorized_keys_preserved':True,'files':1189,'bytes':14252966985,'manifest_sha256':d['result.json']['manifest_sha256']}
  return d
 def test_audited_backup_closes_only_backup_alert(self):
  state=classify(self.accepted());self.assertTrue(state['closed_backup']);self.assertFalse(state['alert'])
 def test_incomplete_or_mismatched_audit_still_alerts(self):
  d=self.accepted()
  for key in d['backup-acceptance.json']:
   changed=copy.deepcopy(d);changed['backup-acceptance.json'].pop(key)
   self.assertTrue(classify(changed)['alert'],key)
  d['result.json']['manifest_sha256']='wrong'
  self.assertTrue(classify(d)['alert'])
 def test_gpu_watchdog_still_runs_after_closed_backup_or_fault(self):
  import direct_watchdog as module
  from unittest.mock import patch
  for error in [None,RuntimeError('fixture')]:
   with patch.object(module,'check',side_effect=error),patch.object(module.runpy,'run_path') as gpu:
    module.main();gpu.assert_called_once_with(str(module.ROOT/'watchdog.py'),run_name='__main__')
 def test_storage_migration_alert_independent_of_closed_backup(self):
  d=self.accepted()
  for status in ['verified','failed']:
   d['storage_migration']={'status':status,'live_argv':None}
   state=classify(d);self.assertTrue(state['closed_backup']);self.assertTrue(state['migration_alert']);self.assertTrue(state['alert'])
  d['compact_storage_audited']=True
  self.assertFalse(classify(d)['alert'])
 def test_running_storage_writer_is_not_terminal(self):
  d=self.accepted();d['storage_migration']={'status':'running','live_argv':'python3 storage-v2/worker.py'}
  self.assertFalse(classify(d)['alert'])
if __name__=='__main__':unittest.main()
