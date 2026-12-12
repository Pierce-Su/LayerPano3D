import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

class GpuMonitorTests(unittest.TestCase):
    def snapshot(self):
        prefix='python -u /workspace/LayerPano3D/scripts/a6000/native_compact.py '
        return dict(state=dict(status='running',index=100,stage='gs'),scenes=[],driver_process=dict(argv=prefix+'root identity '),
                    driver_expected_argv_prefix=prefix,driver_exit=None,free_bytes=100_000_000_000,gpu='busy')
    def run_monitor(self,data):
        script=Path(__file__).with_name('watchdog.py').read_text()
        with tempfile.TemporaryDirectory() as root:
            script=script.replace("BASE=Path('/home/pierce/.hermes/kanban/workspaces/t_07c283e2')",'BASE=Path('+repr(root)+')')
            out=io.StringIO()
            with patch('subprocess.run',return_value=types.SimpleNamespace(returncode=0,stdout=json.dumps(data))),contextlib.redirect_stdout(out):
                try:exec(compile(script,'watchdog.py','exec'),{'__name__':'__main__'})
                except SystemExit:pass
            marker=json.loads((Path(root)/'monitor-last.json').read_text())
            return out.getvalue(),marker
    def test_compact_pid_not_mistaken_for_lost_legacy(self):
        text,_=self.run_monitor(self.snapshot())
        self.assertNotIn('ACTION PM:',text)
    def test_first_compact_scene_checkpoint_wakes_owner(self):
        d=self.snapshot();d['scenes']=[dict(scene='index_0100',complete={'exit':0},stages=[],partials=[])]
        text,_=self.run_monitor(d);self.assertIn('first production compact scene0100',text)
    def test_retired_driver_receipt_separate(self):
        d=self.snapshot();d['historical_driver_exit']={'exit':75}
        text,_=self.run_monitor(d);self.assertNotIn('ACTION PM:',text)
    def test_lost_new_driver_wakes(self):
        d=self.snapshot();d['driver_process']={}
        text,_=self.run_monitor(d);self.assertIn('ACTION PM:',text)
    def test_untrusted_expected_prefix_not_accepted(self):
        d=self.snapshot();d['driver_expected_argv_prefix']='rogue ';d['driver_process']={'argv':'rogue shell'}
        text,_=self.run_monitor(d);self.assertIn('ACTION PM:',text)

if __name__=='__main__':unittest.main()
