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
if __name__=='__main__':unittest.main()
