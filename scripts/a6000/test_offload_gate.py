import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import offload_gate


class GateTests(unittest.TestCase):
    def test_empty_command_executes_only_fixed_reader(self):
        with patch.dict(os.environ, {'SSH_ORIGINAL_COMMAND': ''}), patch('os.execv') as execute:
            offload_gate.main()
        root = Path(offload_gate.__file__).resolve().parent
        execute.assert_called_once_with('/usr/bin/python3', ['/usr/bin/python3', str(root/'offload_remote.py'), 'serve', str(root/'server.json')])

    def test_rejects_any_original_command_without_exec(self):
        for command in ('id', 'layerpano-reader', 'sh -c id', ' ', 'sftp'):
            with self.subTest(command=command), patch.dict(os.environ, {'SSH_ORIGINAL_COMMAND': command}), patch('os.execv') as execute:
                with self.assertRaises(SystemExit) as error:
                    offload_gate.main()
                self.assertEqual(error.exception.code, 64)
                execute.assert_not_called()

    def test_real_process_rejects_nonreader_command(self):
        result = subprocess.run([sys.executable, offload_gate.__file__], input=b'{}', capture_output=True, env={**os.environ, 'SSH_ORIGINAL_COMMAND': 'id'}, timeout=5)
        self.assertEqual(result.returncode, 64)
        self.assertEqual(result.stdout, b'')


if __name__ == '__main__':
    unittest.main()
