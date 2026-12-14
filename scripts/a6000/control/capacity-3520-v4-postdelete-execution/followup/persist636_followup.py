import json,shutil,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-3520-v4-postdelete-execution';P=R/'offload-repo/scripts/a6000/control/capacity-3520-v4-postdelete-execution/followup'
P.mkdir(exist_ok=False)
for n in ['persist636_followup.py','verify636.py','run636-final-verification.log','run636-observation-followup.log','run636-watchdog-followup.log']:
 shutil.copy2(R/n,P/n)
last=sorted(E.glob('observation-*.json'),key=lambda q:q.stat().st_mtime)[-1];shutil.copy2(last,P/last.name)
inv={q.name:dict(bytes=q.stat().st_size,sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for q in P.iterdir()}
(P/'inventory.json').write_text(json.dumps(inv,sort_keys=True,indent=2));print(json.dumps(dict(files=len(inv),path=str(P))))
