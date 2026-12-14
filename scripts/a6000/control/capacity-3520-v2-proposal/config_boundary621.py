"""Local-only deployable metadata; final operational gates remain mandatory."""
import hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'capacity-3520-v2';p=json.loads((O/'plan.json').read_text());d=json.loads((O/'deployment.json').read_text())
config=json.loads((R/'capacity-bc66/backup-config.json').read_text());config.update(identity=d['identity'],plan=d['plan_remote'])
with (O/'backup-config.json').open('x') as f:json.dump(config,f,indent=2,sort_keys=True)
h=hashlib.sha256((R/'offload-repo/scripts/a6000/backup_capacity_source.py').read_bytes()).hexdigest()
shim='import hashlib,sys\nfrom pathlib import Path\nif sys.argv[1:]!=["source"]:raise SystemExit("source-only endpoint")\nruntime=Path('+repr(p['runtime_repo'])+')\nif hashlib.sha256((runtime/"scripts/a6000/backup_capacity_source.py").read_bytes()).hexdigest()!='+repr(h)+':raise RuntimeError("Source adapter changed")\nsys.path.insert(0,str(runtime/"scripts/a6000"))\nfrom backup_capacity_source import serve\nserve('+repr(d['base']+'/backup-config.json')+')\n'
with (O/'source-shim.py').open('x') as f:f.write(shim)
print('Local-only backup config and pinned shim prepared; original white3244935 unchanged')
