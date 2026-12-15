"""Read-only one-shot exit notification for the existing local transfer owner.

No timer, polling, writer, restart, cron, or source/GPU inspection. Block on a
local filesystem event and return the real exit receipt to the terminal notifier.
"""
import ctypes
import json
import os
from pathlib import Path
import sys

D = Path('/home/pierce/research/LayerPano3D/local-preservation-65255216')
libc = ctypes.CDLL(None, use_errno=True)
fd = libc.inotify_init1(os.O_CLOEXEC)
if fd < 0:
    raise OSError(ctypes.get_errno(), 'inotify_init1')
try:
    wd = libc.inotify_add_watch(fd, os.fsencode(D), 0x00000080 | 0x00000100)
    if wd < 0:
        raise OSError(ctypes.get_errno(), 'inotify_add_watch')
    while not (D / 'exit.json').exists():
        os.read(fd, 65536)
    result = json.loads((D / 'exit.json').read_text())
    print('LOCAL_TRANSFER_EXIT_RECEIPT=' + json.dumps(result, sort_keys=True), flush=True)
    print('RECEIPTS=' + json.dumps([json.loads(p.read_text()) for p in sorted(D.glob('*-receipt.json'))], sort_keys=True), flush=True)
    sys.exit(result['exit_code'])
finally:
    os.close(fd)
