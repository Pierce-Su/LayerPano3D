import copy
import unittest
import offload_storage as storage
import native_pilot as native
from test_offload_boundary import BoundaryTests

class ProposalTests(BoundaryTests):
    def test_readonly_proposal_uses_same_export_without_installed_sidecar(self):
        (self.scene/storage.RECORD).unlink()
        export=storage.preflight_proposal(self.scene,self.row,self.plan,self.identity,
                   native.STAGES,self.record,self.entries,self.client(),self.snapshot)
        self.assertTrue(export)
        self.assertFalse((self.scene/storage.RECORD).exists())
        for info in export.values():
            self.assertNotIn('path',info)
            with self.assertRaises(RuntimeError):storage.require_local(info)

    def test_proposal_bad_snapshot_and_control_failclosed(self):
        snapshot=copy.deepcopy(self.snapshot)
        snapshot['responses'][self.record['manifest_sha256']]['entries'][0]['bytes']+=1
        with self.assertRaises(RuntimeError):
            storage.preflight_proposal(self.scene,self.row,self.plan,self.identity,
                native.STAGES,self.record,self.entries,self.client(),snapshot)
        bad=copy.deepcopy(self.record);bad['identity']='wrong'
        with self.assertRaises(RuntimeError):
            storage.preflight_proposal(self.scene,self.row,self.plan,self.identity,
                native.STAGES,bad,self.entries,self.client(),self.snapshot)

if __name__=='__main__':unittest.main()
