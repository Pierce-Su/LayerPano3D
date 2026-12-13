"""Fixed forced-command entry point: never interpret SSH_ORIGINAL_COMMAND."""
import os
from pathlib import Path
import sys


def main():
    if os.environ.get('SSH_ORIGINAL_COMMAND', ''):
        raise SystemExit(64)
    root = Path(__file__).resolve().parent
    os.execv('/usr/bin/python3', ['/usr/bin/python3', str(root / 'offload_remote.py'),
                                'serve', str(root / 'server.json')])


if __name__ == '__main__':
    main()
