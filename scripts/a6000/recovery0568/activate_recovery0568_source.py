"""Activate only the source catalog resolver; verify original white owner unchanged."""
import json
from pathlib import Path
from remote import py
from deploy_direct import pack
from direct_inspect import white
from deploy_campaign_backup import W
ROOT=Path(__file__).resolve().parent;d=json.loads((ROOT/'recovery0568-deployment-v1/deployment.json').read_text())
WHITE_CODE=f'''from pathlib import Path
import sys,json,hashlib
r=Path({W!r});sys.path.insert(0,str(r));import campaign_backup as c
owner=json.loads((r/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode();assert 'campaign_backup.py worker' in argv
assert not (r/'queue-exit.json').exists()
catalog=c.query(r,dict(mode='catalog'))
entries=c.query(r,dict(mode='freeze',scene=5))
from nas_stream import encode
assert hashlib.sha256(encode(entries)).hexdigest()==json.loads((r/'scenes/index_0005/acceptance.json').read_text())['manifest_sha256']
print('WHITE='+json.dumps(dict(owner=owner,argv=argv,catalog=catalog,manifest5_digest=hashlib.sha256(encode(entries)).hexdigest(),white_module_sha=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest(),white_exit=None)))
'''
def parse(out,prefix):return json.loads(next(l[len(prefix):] for l in out.splitlines() if l.startswith(prefix)))
if __name__=='__main__':
 before=parse(white(pack(WHITE_CODE)),'WHITE=');(ROOT/'recovery0568-backup-before.json').write_text(json.dumps(before,indent=2))
 code=f'''from pathlib import Path
import json,hashlib,os,fcntl,sys,subprocess
base=Path({d['base']!r});root=base.parent.parent;source=Path({d['source_root']!r});module=source/'campaign_backup.py'
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
with (root/'.batch.lock').open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert json.loads((root/'state.json').read_text())==json.loads((base/'archive.json').read_text())['state']
 assert not Path('/proc/32349').exists()
 assert h(module)=={d['source_old_sha']!r}
 keyfile=Path('/root/.ssh/authorized_keys');keysha=h(keyfile)
 previous=source/'campaign_backup.pre-fault.py'
 with previous.open('xb') as stream:stream.write(module.read_bytes());stream.flush();os.fsync(stream.fileno())
 previous.chmod(0o444)
 shim=base/'source-shim.py';assert h(shim)=={d['source_new_sha']!r}
 temp=source/'campaign_backup.fault0568-publish.py'
 with temp.open('xb') as stream:stream.write(shim.read_bytes());stream.flush();os.fsync(stream.fileno())
 temp.chmod(0o444);os.replace(temp,module)
 assert h(keyfile)==keysha
 receipt=dict(original_sha=h(previous),active_sha=h(module),authorized_keys_unchanged=True,authorized_keys_sha=keysha,white_worker_replaced=False,generation_launched=False)
 (base/'source-activation.json').write_text(json.dumps(receipt,indent=2))
 print('ACTIVATED='+json.dumps(receipt))
'''
 activation=parse(py(pack(code)),'ACTIVATED=')
 after=parse(white(pack(WHITE_CODE)),'WHITE=')
 assert before['owner']==after['owner'] and before['argv']==after['argv'] and before['white_module_sha']==after['white_module_sha']
 assert before['catalog']['completed']==after['catalog']['completed'] and after['catalog']['failed']==[dict(index=568,reason='method_failed/no_retained_foreground')]
 assert before['manifest5_digest']==after['manifest5_digest']
 (ROOT/'recovery0568-backup-compatibility.json').write_text(json.dumps(dict(before=before,after=after,activation=activation,verified=True),indent=2))
 print('BACKUP_COMPATIBILITY_VERIFIED')
