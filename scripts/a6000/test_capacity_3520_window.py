"""CPU tests: campaign override cannot loosen normal boundaries or skip SHA."""
import copy
import json
import os
from pathlib import Path
import time
import unittest
from unittest.mock import patch
import capacity_3520_window as campaign
import offload_boundary as boundary
import offload_remote as remote
from test_offload_storage import OffloadFixture


class WindowTests(OffloadFixture):
    def setUp(self):
        super().setUp()
        self.control = self.root/'server'
        self.control.mkdir()
        self.server = dict(control_root=str(self.control), data_root=str(self.nas), manifests={})
        for i in range(38):
            entries = [dict(e, fixture_scope=i) for e in self.entries]
            pin = remote.digest(entries)
            acceptance = dict(self.acceptance, manifest_sha256=pin)
            (self.control/f'{i}.json').write_text(json.dumps(entries))
            (self.control/f'{i}-accepted.json').write_text(json.dumps(acceptance))
            self.server['manifests'][pin] = dict(manifest=f'{i}.json', acceptance=f'{i}-accepted.json')
        self.pins = list(self.server['manifests'])
        self.patchers = [patch.object(campaign, 'DATA_ROOT', str(self.nas)),
                         patch.object(campaign, 'PINS_SHA256', remote.digest(sorted(self.pins)))]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)
        now = time.time()
        self.request = dict(protocol=boundary.PROTOCOL, nonce='a'*64, launch_id='b'*64,
            plan_identity='c'*64, issued=now, expires=now+7200,
            manifests=self.pins, freshness_policy=campaign.POLICY)

    def snapshot(self):
        return boundary.attest(self.request, self.server)

    def validate(self, snapshot):
        return boundary.validate(snapshot, self.request, self.request['plan_identity'], self.pins)

    def test_real_fullhash_all38_and_receipt(self):
        with patch.object(campaign, 'stable', wraps=campaign.stable) as hashed:
            snapshot = self.snapshot()
            self.assertEqual(hashed.call_count, 38*len(self.entries))
        self.validate(snapshot)
        self.assertEqual(snapshot['stability']['files'], 38*len(self.entries))
        self.assertEqual(snapshot['stability']['fields'], list(campaign.STAT_FIELDS))
        self.assertEqual(snapshot['request'], self.request)
        self.assertLess(len(json.dumps(snapshot)), boundary.SNAPSHOT_LIMIT)

    def test_default900_unchanged(self):
        request = dict(self.request)
        request.pop('freshness_policy')
        with self.assertRaises(RuntimeError): boundary.context(request)
        request['expires'] = request['issued']+900
        boundary.context(request)
        request['expires'] += .01
        with self.assertRaises(RuntimeError): boundary.context(request)

    def test_wrong_policy_pins_count_failclosed(self):
        for updates in [dict(freshness_policy='other'), dict(manifests=self.pins[:-1]),
                        dict(manifests=['0'*64]+self.pins[1:]), dict(manifests=self.pins[:-1]+[self.pins[0]])]:
            with self.assertRaises(RuntimeError): boundary.context(dict(self.request, **updates))

    def test_fixed_window_no_future_expiry_extension(self):
        for updates in [dict(expires=self.request['expires']+.01), dict(issued=time.time()+1),
                        dict(issued=time.time()-7201, expires=time.time()-1)]:
            with self.assertRaises(RuntimeError): boundary.context(dict(self.request, **updates))

    def test_policy_must_be_bound_in_expected_plan(self):
        snapshot = self.snapshot()
        expected = dict(self.request)
        expected.pop('freshness_policy')
        with self.assertRaises(RuntimeError): boundary.validate(snapshot, expected, expected['plan_identity'], self.pins)

    def test_plan_scope(self):
        plan = dict(output=campaign.OUTPUT, resume_identity=campaign.PREDECESSOR,
            offload_remote=dict(freshness_policy=campaign.POLICY), offload_manifests=dict(enumerate(self.pins)))
        campaign.check_plan(plan)
        for key in ('output', 'resume_identity'):
            with self.assertRaises(RuntimeError): campaign.check_plan(dict(plan, **{key:'other'}))

    def test_singlecollector_lock(self):
        with campaign.collector_lock(self.server):
            with self.assertRaises(BlockingIOError): self.snapshot()
        self.validate(self.snapshot())

    def test_hash_mismatch_no_snapshot(self):
        self.remote_payload().write_bytes(b'corrupt')
        with self.assertRaises(RuntimeError): self.snapshot()

    def test_missing_no_snapshot(self):
        self.remote_payload().unlink()
        with self.assertRaises(RuntimeError): self.snapshot()

    def test_deadline_during_hash_no_snapshot(self):
        path = self.remote_payload()
        with patch.object(campaign, 'guard', side_effect=[None, None, RuntimeError('expired while hashing')]):
            with self.assertRaises(RuntimeError): campaign.stable(path, self.request)

    def test_monotonic_budget_not_renewed_by_wallclock_rollback(self):
        with patch.object(campaign.time, 'monotonic', return_value=100):
            deadline = campaign.Deadline(self.request)
        with patch.object(campaign.time, 'monotonic', return_value=7301), patch.object(campaign.time, 'time', return_value=self.request['issued']):
            with self.assertRaises(RuntimeError): deadline()

    def test_identity_change_during_hash(self):
        path = self.remote_payload()
        identity = campaign.stat_identity(path)
        changed = list(identity);changed[1] += 1
        with patch.object(campaign, 'stat_identity', side_effect=[identity, changed]):
            with self.assertRaises(RuntimeError): campaign.stable(path, self.request)

    def test_final_stability_rechecks_without_rehash_or_renewal(self):
        snapshot = self.snapshot()
        with patch.object(campaign, 'stable', side_effect=AssertionError('no rehash')):
            checked = campaign.stability(snapshot, self.server)
        self.validate(checked)
        self.assertEqual(snapshot['request'], checked['request'])
        self.assertEqual(snapshot['finished'], checked['finished'])
        self.assertEqual(snapshot['stat_identities'], checked['stat_identities'])

    def test_final_stat_each_field_changed_failclosed(self):
        snapshot = self.snapshot()
        identity = campaign.stat_identity(self.remote_payload())
        for i in range(5):
            changed = list(identity);changed[i] += 1
            with patch.object(campaign, 'stat_identity', return_value=changed):
                with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)

    def test_final_same_size_new_bytes_ctime_detected(self):
        snapshot = self.snapshot()
        path = self.remote_payload();before = path.stat()
        original = path.read_bytes();path.write_bytes(bytes([original[0]^1])+original[1:])
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)

    def test_final_missing_symlink_or_metadata_changed(self):
        snapshot = self.snapshot()
        first = next(iter(self.server['manifests'].values()))
        acceptance = self.control/first['acceptance']
        acceptance.write_text('{}')
        with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)

    def test_receipt_required_and_bound_to_all_identity_and_payload(self):
        snapshot = self.snapshot()
        for mutation in ('absent', 'count', 'stat', 'field'):
            bad = copy.deepcopy(snapshot)
            if mutation == 'absent': bad.pop('stability')
            elif mutation == 'count': bad['stability']['files'] -= 1
            elif mutation == 'field': bad['stability']['fields'].pop()
            else: next(iter(bad['stat_identities'].values())).clear()
            with self.assertRaises(RuntimeError): self.validate(bad)

    def test_final_symlink_and_missing_failclosed(self):
        snapshot = self.snapshot()
        path = self.remote_payload()
        saved = path.with_name(path.name+'.saved')
        path.rename(saved)
        with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)
        path.symlink_to(saved)
        with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)

    def test_final_expired_no_new_receipt(self):
        snapshot = self.snapshot()
        with patch.object(boundary.time, 'time', return_value=self.request['expires']+1):
            with self.assertRaises(RuntimeError): campaign.stability(snapshot, self.server)
            with self.assertRaises(RuntimeError): self.validate(snapshot)


if __name__ == '__main__':
    unittest.main()
