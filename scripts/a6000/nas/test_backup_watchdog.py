import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import combined_watchdog as watch


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.patch=patch.object(watch,'ROOT',self.root); self.patch.start(); self.addCleanup(self.patch.stop)
        self.put('backup-scene0003-launch.json',dict(pid=999999999))
        (self.root/'backup-scene0003-progress.jsonl').write_text('{}\n')

    def put(self,name,data): (self.root/name).write_text(json.dumps(data))

    def output(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out): watch.backup_status()
        return out.getvalue()

    def test_lost_driver_wakes_same_card(self):
        out=self.output()
        self.assertIn('unblock SAME t_07c283e2',out)
        self.assertIn('Do NOT wait for GPU capacity',out)

    def test_failed_exit_wakes_same_card(self):
        self.put('backup-scene0003-exit.json',dict(exit=1))
        out=self.output(); self.assertIn('unblock SAME',out); self.assertNotIn('BACKUP VERIFIED',out)

    def test_verified_backup_wakes_before_capacity(self):
        self.put('backup-scene0003-exit.json',dict(exit=0))
        self.put('backup-scene0003-result.json',dict(event='verified',files=1189,verified_entries=[]))
        out=self.output(); self.assertIn('BACKUP VERIFIED',out); self.assertIn('not all68 generation',out)

    def test_partial_json_line_not_fault(self):
        (self.root/'backup-scene0003-progress.jsonl').write_text('{"received_bytes":123}\n{"event":')
        out=self.output(); self.assertIn('123',out)


if __name__=='__main__': unittest.main()
