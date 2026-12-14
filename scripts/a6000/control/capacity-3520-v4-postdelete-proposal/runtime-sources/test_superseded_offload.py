"""Regression: pinned superseded pointer, deleted local payload, verified NAS."""
import copy
import json
from pathlib import Path
from unittest.mock import patch
import unittest
import compact_storage as c
import offload_storage as off
import serial_capacity as serial
from test_offload_storage import OffloadFixture


class SupersededOffloadTests(OffloadFixture):
    def setUp(self):
        super().setUp()
        self.plan['offload_remote'] = dict(namespace=self.ns, transport='fixture',
                                         manifest_pins=[self.record['manifest_sha256']])
        self.pointer = self.scene/'storage-index.json'
        ptr = json.loads(self.pointer.read_text())
        self.migration = c.safe(self.scene, ptr['migration'])
        self.data = json.loads(self.migration.read_text())
        rel = str(self.pointer.relative_to(self.scene.parent))
        self.old = dict(retained_controls={rel:'0'*64},
                        plan=dict(scenes=[self.row]), state=dict(pending=[5]))
        self.current = dict(retained_controls={rel:c.sha(self.pointer)})
        self.proofs = 0

    def proof(self, config, pin, entries, acceptance):
        self.proofs += 1
        self.assertEqual(pin, self.record['manifest_sha256'])
        self.assertEqual(config['manifest_pins'], [pin])
        for e in entries:
            off.checked(self.nas/e['destination_relative'], e['bytes'], e['sha256'])

    def verify(self):
        with patch('offload_remote.verify', side_effect=self.proof):
            serial.verify_controls(self.scene.parent, self.old, self.current, self.plan)

    def test_pinned_superseded_absent_local_verified_nas(self):
        self.assertFalse((self.scene/self.data['entries'][0]['canonical']).exists())
        self.verify()
        self.assertEqual(self.proofs, 1)
        with self.assertRaises(RuntimeError): c.verify(self.scene, self.data)
        with patch('offload_remote.verify', side_effect=self.proof):
            exports = off.verify_completed(self.scene,self.row,self.plan,'current',
                serial.n.STAGES,{},self.plan['offload_remote'])
        for info in exports.values():
            with self.assertRaises(RuntimeError): off.require_local(info)

    def test_wrong_historical_hash_size_uri_canonical(self):
        for key, value in [('sha256','f'*64),('size',999),('uri','file:///wrong'),
                           ('canonical','stage_2_panodepth/payload/missing')]:
            with self.subTest(key=key):
                data=copy.deepcopy(self.data);data['entries'][0][key]=value
                with patch('offload_remote.verify',side_effect=self.proof):
                    with self.assertRaises(RuntimeError):
                        serial.verify_superseded_migration(self.scene,data,self.plan)

    def test_wrong_manifest_pin(self):
        self.plan['offload_manifests']['5']='f'*64
        with self.assertRaises(RuntimeError): self.verify()

    def test_changed_local_control(self):
        (self.scene/'complete.json').write_text('{}')
        with self.assertRaises((RuntimeError,KeyError)): self.verify()

    def test_changed_migration_control(self):
        self.migration.write_text('{}')
        with self.assertRaises(RuntimeError): self.verify()

    def test_changed_current_pointer_pin(self):
        self.current['retained_controls']={}
        with self.assertRaises(RuntimeError): self.verify()

    def test_missing_proof(self):
        with patch('offload_remote.verify',side_effect=RuntimeError('missing proof')):
            with self.assertRaises(RuntimeError):
                serial.verify_controls(self.scene.parent,self.old,self.current,self.plan)

    def test_corrupt_nas_bytes(self):
        e=next(e for e in self.entries if '/payload/' in e['source'])
        (self.nas/e['destination_relative']).write_bytes(b'corruption')
        with self.assertRaises(RuntimeError): self.verify()

    def test_unapproved_missing_local_without_record_or_plan(self):
        with self.assertRaises(RuntimeError):
            serial.verify_controls(self.scene.parent,self.old,self.current)
        (self.scene/off.RECORD).unlink()
        with self.assertRaises(RuntimeError): self.verify()

    def test_not_superseded_missing_local_still_local_only(self):
        # Ordinary migration verifier remains strict; no offload bypass API added.
        with self.assertRaises(RuntimeError): c.verify(self.scene,self.data)

    def test_local_corrupt_even_with_valid_nas(self):
        path=self.scene/self.data['entries'][0]['canonical']
        path.write_bytes(b'bad retained bytes')
        with self.assertRaises(RuntimeError): self.verify()

    def test_wrong_export_uri_size_hash_manifest(self):
        with patch('offload_remote.verify',side_effect=self.proof):
            exports=off.verify_completed(self.scene,self.row,self.plan,'current',
                serial.n.STAGES,{},self.plan['offload_remote'])
        first=next(iter(exports))
        for key,value in [('uri','ssh://wrong/x'),('size',999),('sha256','f'*64),
                          ('manifest_sha256','f'*64)]:
            with self.subTest(key=key):
                bad=copy.deepcopy(exports);bad[first][key]=value
                with patch.object(off,'verify_completed',return_value=bad):
                    with self.assertRaises(RuntimeError):
                        serial.verify_superseded_migration(self.scene,self.data,self.plan)


if __name__=='__main__': unittest.main()
