"""Transport-size fixtures, NOT production NAS acceptance evidence."""
import json
from pathlib import Path
import secrets
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import offload_boundary as boundary
import offload_remote as remote


class AggregateLimitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        now = time.time()
        pins = [format(i, '064x') for i in range(38)]
        self.request = dict(protocol=boundary.PROTOCOL, nonce=secrets.token_hex(32),
                            launch_id=secrets.token_hex(32), plan_identity=secrets.token_hex(32),
                            issued=now-1, expires=now+600,
                            manifests=[format(i, '064x') for i in range(38)])
        self.snapshot = dict(protocol=boundary.PROTOCOL, request=self.request,
                             started=now, finished=now, responses={
                                 p: dict(entries=[dict(destination_relative='fixture/'+'x'*130,
                                                      bytes=123, sha256='a'*64)]*400)
                                 for p in pins})
        self.data = self.root/'fixture.json'
        self.data.write_text(json.dumps(self.snapshot))
        self.program = self.root/'emit.py'
        self.program.write_text('import sys\nfrom pathlib import Path\nsys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())\n')
        self.argv = [sys.executable, str(self.program), str(self.data)]

    def test_real_process_38pin_aggregate_exceeds_per_manifest_ceiling(self):
        self.assertGreater(self.data.stat().st_size, remote.LIMIT)
        self.assertLess(self.data.stat().st_size, boundary.SNAPSHOT_LIMIT)
        self.assertEqual(boundary.collect(self.argv, self.request), self.snapshot)
        self.assertEqual(remote.LIMIT, 2_000_000)

    def test_real_process_previous_ceiling_reproduces_failure(self):
        with patch.object(boundary, 'SNAPSHOT_LIMIT', remote.LIMIT):
            with self.assertRaisesRegex(RuntimeError, 'Controller verification failed'):
                boundary.collect(self.argv, self.request)

    def test_real_process_new_ceiling_still_rejects_oversize(self):
        self.data.write_bytes(b' '*(boundary.SNAPSHOT_LIMIT+1))
        with self.assertRaisesRegex(RuntimeError, 'Controller verification failed'):
            boundary.collect(self.argv, self.request)


if __name__ == '__main__':
    unittest.main()
