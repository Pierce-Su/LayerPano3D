import datetime as dt,hashlib,json
from pathlib import Path
from direct_inspect import white
from deploy_direct import W,pack
ROOT=Path(__file__).resolve().parent
final=json.loads((ROOT/'nas0003-final-verified-manifest.json').read_text())
revoked=json.loads((ROOT/'direct-taskkey-revocation.json').read_text())
assert final['all_relativepath_size_sha256_equal'] and revoked['independent_readback_verified'] and revoked['other_lines_preserved']
audit=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),files=final['files'],bytes=final['bytes'],
 manifest_sha256=final['original_manifest_sha256'],all_relativepath_size_sha256_equal=True,
 task_publickey_revoked=True,revocation_independent_readback_verified=True,other_authorized_keys_preserved=True,
 removed_authorized_line_sha256=revoked['exact_removed_line_sha256'],
 destination_manifest_filename='destination-verified-manifest.json',
 destination_entries_sha256=hashlib.sha256(json.dumps(final['entries'],sort_keys=True,separators=(',',':')).encode()).hexdigest(),
 cleanup_performed=False,gpu_batch_complete=False)
# Compare normalized entries, independent of JSON whitespace.
out=white(pack(f'''import hashlib,json
from pathlib import Path
r=Path({W!r});audit={audit!r}
assert json.loads((r/'exit.json').read_text())['exit']==0
manifest=json.loads((r/'destination-verified-manifest.json').read_text())
assert manifest['all_relativepath_size_sha256_equal']
assert hashlib.sha256(json.dumps(manifest['entries'],sort_keys=True,separators=(',',':')).encode()).hexdigest()==audit['destination_entries_sha256']
p=r/'backup-acceptance.json';assert not p.exists()
with p.open('x') as f:json.dump(audit,f,indent=2)
print('BACKUP_ACCEPTANCE_WRITTEN')
'''))
white(pack(f'''import json
from pathlib import Path
assert json.loads(Path({(W+'/backup-acceptance.json')!r}).read_text())=={audit!r}
print('BACKUP_ACCEPTANCE_READBACK_VERIFIED')
'''))
(ROOT/'backup-acceptance.json').write_text(json.dumps(audit,indent=2)+'\n')
print(json.dumps(dict(acceptance=audit,controller_result=final['controller_result'],independent_destination_verification_seconds=final['seconds']),indent=2))
