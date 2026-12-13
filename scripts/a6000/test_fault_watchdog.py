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
    def run_monitor(self,data,binding=None):
        script=Path(__file__).with_name('fault_watchdog_runtime.py').read_text()
        with tempfile.TemporaryDirectory() as root:
            if binding:(Path(root)/'recovery0568-monitor.json').write_text(json.dumps(binding))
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

    def bound(self):
        d=self.snapshot();binding=dict(pid=88778,identity='successor',process_prefix='python -u /fixed/successor.py ',observer='/fixed/observer.py',launch_path='/fixed/launch.json')
        d.update(expected_identity='successor',driver_expected_argv_prefix=binding['process_prefix'],driver_process=dict(pid=88778,argv=binding['process_prefix']+'root identity'),historical_compact_exit=dict(exit=1,pid=32349))
        d['state'].update(identity='successor',failed=[dict(index=568)],pending=[587])
        return d,binding

    def test_bound_successor_not_retired_fault(self):
        d,binding=self.bound();text,_=self.run_monitor(d,binding)
        self.assertNotIn('ACTION PM:',text)

    def test_bound_wrong_identity_is_lost(self):
        d,binding=self.bound();d['state']['identity']='old'
        text,_=self.run_monitor(d,binding);self.assertIn('ACTION PM:',text)

    def test_bound_wrong_pid_is_lost(self):
        d,binding=self.bound();d['driver_process']['pid']=32349
        text,_=self.run_monitor(d,binding);self.assertIn('ACTION PM:',text)

    def test_exhausted_with_failure_wakes_not_all_success(self):
        d,binding=self.bound();d['state']['status']='completed-with-method-failure'
        text,_=self.run_monitor(d,binding);self.assertIn('ACTION PM:',text)

class TransportFaultTests(unittest.TestCase):
    def exercise(self, response=None, exception=None):
        script=Path(__file__).with_name('fault_watchdog_runtime.py').read_text()
        with tempfile.TemporaryDirectory() as root:
            script=script.replace("BASE=Path('/home/pierce/.hermes/kanban/workspaces/t_07c283e2')",'BASE=Path('+repr(root)+')')
            out=io.StringIO()
            with patch('subprocess.run',return_value=response,side_effect=exception) as transport,contextlib.redirect_stdout(out):
                with self.assertRaises(SystemExit) as stopped:
                    exec(compile(script,'watchdog.py','exec'),{'__name__':'__main__'})
                self.assertEqual(stopped.exception.code,0)
                self.assertEqual(transport.call_count,1)
            faults=list((Path(root)/'observations').glob('*-monitor-fault.json'))
            self.assertEqual(len(faults),1)
            receipt=json.loads(faults[0].read_text())
            text=out.getvalue()
            self.assertIn('CURRENT compact driver32349',text)
            self.assertNotIn('inspect original driver20019',text)
            self.assertIn('workload_outcome',faults[0].read_text())
            self.assertEqual(receipt['workload_outcome'],'unknown')
            self.assertNotIn('DO_NOT_LEAK',text+faults[0].read_text())
            return receipt

    def test_nonzero_ssh_retains_unknown_and_no_sensitive_output(self):
        receipt=self.exercise(response=types.SimpleNamespace(returncode=4,stdout='DO_NOT_LEAK',stderr='DO_NOT_LEAK'))
        self.assertEqual(receipt['returncode'],4)
        self.assertEqual(receipt['category'],'transport-exit')

    def test_timeout_reports_unknown_without_unhandled_traceback(self):
        import subprocess
        receipt=self.exercise(exception=subprocess.TimeoutExpired('ssh',100,output='DO_NOT_LEAK'))
        self.assertEqual(receipt['category'],'transport-timeout')

    def test_spawn_failure_reports_unknown(self):
        receipt=self.exercise(exception=OSError('DO_NOT_LEAK'))
        self.assertEqual(receipt['category'],'transport-launch-error')

if __name__=='__main__':unittest.main()
