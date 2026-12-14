"""Read original worker and query using its existing credential; no writes."""
import json,time
from pathlib import Path
from direct_inspect import white
from deploy_direct import pack
from deploy_campaign_backup import W
ROOT=Path(__file__).resolve().parent
code=f'''from pathlib import Path
import json,sys,time,hashlib
r=Path({W!r});sys.path.insert(0,str(r));import campaign_backup as c
owner=json.loads((r/'queue-owner.json').read_text());assert owner['pid']==3244935
argv=(Path('/proc')/str(owner['pid'])/'cmdline').read_bytes().replace(b'\\0',b' ').decode()
assert 'campaign_backup.py worker' in argv
exit=json.loads((r/'queue-exit.json').read_text()) if (r/'queue-exit.json').exists() else None
catalog=c.query(r,dict(mode='catalog'))
entries=c.query(r,dict(mode='freeze',scene=5))
from nas_stream import encode
pin=hashlib.sha256(encode(entries)).hexdigest()
assert pin=='68f483d64a3fa584125e40f47c0fc6857a0e4c92e390bcd01777cfb0345f5b29'
assert 647 in catalog['completed'] and 627 in catalog['completed'] and 568 not in catalog['completed']
assert catalog['identity']=='352032b855f2011308f237de668036cfad8da481dd5454807d4bbb7f7049f69c',catalog
state=json.loads((r/'queue-state.json').read_text())
print('WHITE='+json.dumps(dict(utc=time.time(),owner=owner,argv=argv,exit=exit,catalog=catalog,state=state,manifest5_sha256=pin,worker_sha256=hashlib.sha256((r/'campaign_backup.py').read_bytes()).hexdigest())))
'''
raw=white(pack(code),timeout=120)
d=json.loads(next(l[6:] for l in raw.splitlines() if l.startswith('WHITE=')))
p=ROOT/('transport616-white-'+str(time.time_ns())+'.json');p.write_text(json.dumps(d,indent=2));print('EVIDENCE',p)
