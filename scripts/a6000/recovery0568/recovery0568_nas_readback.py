"""Read only the original backup owner's current control receipts."""
import json
from pathlib import Path
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W
code=f'''from pathlib import Path
import json,time,hashlib
root=Path({W!r});s=json.loads((root/'queue-state.json').read_text());o=json.loads((root/'queue-owner.json').read_text())
accepted=sorted(set(s['verified']+s['skipped_prior_verified']))
receipts=[]
for index in s['verified']:
 p=root/'scenes'/('index_%04d'%index)/'acceptance.json';a=json.loads(p.read_text());assert a['index']==index and a['status']=='verified'
 receipts.append(dict(index=index,acceptance_sha=hashlib.sha256(p.read_bytes()).hexdigest(),manifest_sha=a['manifest_sha256'],bytes=a['bytes']))
p=Path('/proc')/str(o['pid'])/'cmdline';assert o['pid']==3244935 and p.exists()
print('NAS='+json.dumps(dict(utc=time.time(),owner=o,argv=p.read_bytes().replace(b'\\0',b' ').decode(),state=s,exit=json.loads((root/'queue-exit.json').read_text()) if (root/'queue-exit.json').exists() else None,accepted=accepted,accepted_count=len(accepted),acceptance_receipts=receipts,verification_scope='Readback of acceptance controls; not a new full-payload NAS rehash')))
'''
out=white(pack(code));data=json.loads(next(l[4:] for l in out.splitlines() if l.startswith('NAS=')))
Path('recovery0568-nas-final.json').write_text(json.dumps(data,indent=2));print('ACCEPTED',data['accepted_count'],'CURRENT',data['state']['current'],'EXIT',data['exit'])
