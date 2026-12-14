"""Read back exact installed execution controls and original credential bindings.
No payload copy, remote writes, key changes or writer/model actions.
"""
import contextlib, io, json, time, hashlib
from pathlib import Path
from execute_bc66 import COMMON, ROOT, D, E, d, source, white, pack, W, S, save
from deploy_campaign_backup import KEY
code=COMMON+'''installed()
names=['archive.json','plan.json','exact-cleanup-candidate.json','deployment.json','backup-config.json','source-shim.py','source-before.py','source-before-config.json','cleanup-result.json','deletion-ledger.jsonl','launch-intent.json','launch.json','snapshot.json']
for key in candidate['scenes']:names+=['scene-'+key+'-offload.json','scene-'+key+'-manifest.json']
files={name:dict(text=(base/name).read_text(),sha256=h(base/name),bytes=(base/name).stat().st_size) for name in names}
assert json.loads(files['cleanup-result.json']['text'])['ledger_sha']==files['deletion-ledger.jsonl']['sha256']
ledger=[json.loads(line) for line in files['deletion-ledger.jsonl']['text'].splitlines()]
assert len(ledger)==5224
assert [r['entry'] for r in ledger if r['action']=='intent']==candidate['files']
assert [r['entry'] for r in ledger if r['action']=='deleted']==candidate['files']
assert all(not Path(e['source']).exists() for e in candidate['files'])
result=dict(files=files,utc=time.time(),mutation=False,retained=retained(True),authorized_sha256=h('/root/.ssh/authorized_keys'),runtime_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=runtime,text=True).strip(),native_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip(),native_diff=subprocess.check_output(['git','diff','HEAD','--stat'],cwd=n.REPO,text=True))
print('ARCHIVED='+json.dumps(result))
'''
data=source(code,'ARCHIVED=')
freeze=json.loads((E/'freeze.json').read_text());staged=json.loads((E/'staged.json').read_text())
for name,hash_ in freeze['files'].items():assert data['files'][name]['sha256']==hash_,name
assert data['authorized_sha256']==staged['keys_sha']
save('remote-controls.json',data)
# Original white worker file/key-public/trust/scope pins, using the existing
# authenticated route. Private key never leaves white and is not printed.
scope=json.loads((ROOT/'campaign-backup-scope.json').read_text())
code=f'''from pathlib import Path
import json,hashlib,sys,time
r=Path({W!r});scope=json.loads((r/'scope.json').read_text());assert scope=={scope!r}
key=Path.home()/{KEY!r};assert key.is_file() and key.stat().st_mode&0o777==0o600
assert key.with_suffix('.pub').read_text().strip()==scope['public_key']
assert scope['expiry']=='20261220000000Z'
endpoint=json.loads((r/'endpoint.json').read_text());assert endpoint==scope['endpoint']
pins=(r/'known_hosts').read_text();assert pins.startswith(endpoint['alias']+' ssh-ed25519 ')
assert json.loads((r/'settings.json').read_text())==dict(key_path={KEY!r})
owner=json.loads((r/'queue-owner.json').read_text());assert owner['pid']==3244935
assert 'campaign_backup.py worker' in (Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
assert not (r/'queue-exit.json').exists()
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert h(r/'campaign_backup.py')=='e1b15c034395a28a177d759fe8102fe16e530fbcf3ce52003547dd6562cfcd5b'
print('CREDENTIALS='+json.dumps(dict(utc=time.time(),pid=owner['pid'],exit=None,expiry=scope['expiry'],original_public_key_matches=True,private_key_mode='0600',private_key_not_exported=True,scope_original=True,endpoint_original=True,hashes={{name:h(r/name) for name in ['campaign_backup.py','direct_pull.py','known_hosts','endpoint.json','settings.json','scope.json']}},key_public_sha=h(key.with_suffix('.pub')))))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code))
proof=json.loads(next(line[len('CREDENTIALS='):] for line in raw.splitlines() if line.startswith('CREDENTIALS=')))
save('original-credential-bindings.json',proof)
# Exact authorized line still present, no expiry substitution.
code=COMMON+f'''scope={scope!r}
assert scope['authorized_line'] in Path('/root/.ssh/authorized_keys').read_text().splitlines()
assert h('/root/.ssh/authorized_keys')=={staged['keys_sha']!r}
assert h(Path({S+'/campaign_backup.py'!r}))==h(base/'source-shim.py')
print('TRUST='+json.dumps(dict(authorized_sha=h('/root/.ssh/authorized_keys'),exact_original_line=True,expiry=scope['expiry'],installed_source_sha=h(base/'source-shim.py'),mutation=False)))
'''
trust=source(code,'TRUST=');save('original-source-trust.json',trust)
print(json.dumps(dict(files_archived=len(data['files']),ledger_records=len(data['files']['deletion-ledger.jsonl']['text'].splitlines()),authorized_keys_unchanged=True,credentials=proof,native_head=data['native_head'],runtime_head=data['runtime_head']),indent=2))
