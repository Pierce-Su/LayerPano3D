"""Readonly dedicated NAS-reader key lifecycle alarm, never provisions/revokes."""
import datetime as dt
import json
from pathlib import Path
import shlex
import subprocess


def classify(scope, present, retirement, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    expiry = dt.datetime.strptime(scope['expiry'], '%Y%m%d%H%M%SZ').replace(tzinfo=dt.timezone.utc)
    retired = bool(retirement and retirement.get('key_active') is False)
    alert = present if retired else (not present or now >= expiry or (expiry-now).total_seconds() <= 3600)
    return dict(alert=bool(alert), key_present=present, retired=retired,
                expired=now >= expiry, expiry=scope['expiry'],
                reason='retired-key-reappeared' if retired and present else
                       'retired-key-absent' if retired else 'reader-key-lifecycle')


def check(root, white_argv):
    root = Path(root)
    path = root/'production-reader-scope.json'
    if not path.exists():
        return None
    scope = json.loads(path.read_text())
    retirement_path = root/'production-reader-retirement.json'
    retirement = json.loads(retirement_path.read_text()) if retirement_path.exists() else None
    code = ('from pathlib import Path;import json;'
            'p=Path.home()/".ssh/authorized_keys";'
            'raw=p.read_text();'
            'print(json.dumps(dict(present='+repr(scope['authorized_line'])+' in raw.splitlines())))')
    p = subprocess.run(white_argv+['/usr/bin/python3 -c '+shlex.quote(code)], capture_output=True, text=True, timeout=45)
    if p.returncode:
        raise RuntimeError('reader lifecycle observation unavailable')
    status = classify(scope, json.loads(p.stdout)['present'], retirement)
    (root/'production-reader-watchdog-status.json').write_text(json.dumps(status,indent=2))
    if status['alert']:
        print('INTERNAL PM ONLY t_07c283e2 dedicated NAS reader '+json.dumps(status)+
              '; SAME Developer inspect exact reader key; never auto-register/extend/replay or touch continuous-backup key.')
    return status
