"""One inspected backup-only fix/relaunch after exit1 before any transfer."""
import json
from pathlib import Path
from deploy_campaign_backup import S,W,ROOT
from deploy_direct import pack
from direct_inspect import white
from remote import py
old=(ROOT/'campaign_backup.py').read_text().replace('    frozen.parent.mkdir(parents=True,exist_ok=True)\n','')
new=(ROOT/'campaign_backup.py').read_text()
py(pack(f'''from pathlib import Path
p=Path({S!r})/'campaign_backup.py';assert p.read_text()=={old!r}
p.write_text({new!r});print('source backup-only fix deployed')
'''))
white(pack(f'''from pathlib import Path
import json,subprocess,fcntl
r=Path({W!r});owner=json.loads((r/'queue-owner.json').read_text())
assert not Path('/proc/'+str(owner['pid'])+'/cmdline').exists()
assert json.loads((r/'queue-exit.json').read_text())['exit']==1
assert not (r/'scenes/index_0005/owner.json').exists()
with (r/'writer.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 p=r/'campaign_backup.py';assert p.read_text()=={old!r};p.write_text({new!r})
 archive=r/'attempt1-missing-manifest-parent';archive.mkdir()
 for name in ['queue-owner.json','queue-state.json','queue-exit.json','queue.log','catalog-stderr.log','launch.json']:
  (r/name).rename(archive/name)
with (r/'queue.log').open('xb') as log:
 p=subprocess.Popen(['/usr/bin/python3',str(r/'campaign_backup.py'),'worker'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
(r/'launch.json').write_text(json.dumps(dict(pid=p.pid,argv=['/usr/bin/python3',str(r/'campaign_backup.py'),'worker'])))
print(json.dumps(dict(pid=p.pid,backup_only_resume=True,previous_attempt_preserved=True)))
'''))
