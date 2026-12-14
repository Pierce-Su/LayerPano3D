"""Archive this preparation's actual local control scripts into the user's fork."""
import shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent;repo=ROOT/'offload-repo';dest=repo/'scripts/a6000/control/capacity-bc66'
dest.mkdir(parents=True,exist_ok=False)
for name in ('audit_capacity_bc66.py','collect_capacity_bc66.py','prepare_capacity_bc66.py','archive_rejected_capacity_bc66.py','run_serial_capacity_tests.py','package_capacity_bc66.py','inspect_capacity_hash_reader.py','publish_capacity_bc66.py'):
 shutil.copy2(ROOT/name,dest/name)
(dest/'README.md').write_text('Executed local preparation control-script archive only. Scripts ran from the task workspace with the previously approved remote/white SSH helpers; these are not automatic production entrypoints. No remote writes, deployment, cleanup or launch occurred. Runtime candidate70654f9 is immutable; later commits archive evidence/control only. Bulk manifests and full evidence are in capacity-bc66-handoff.zip, not Git. Current source remains bc66 exit75/0647 GS45+1+22 and original white3244935. PM separate exactlist/version GO required.\n')
subprocess.run(['git','diff','--check'],cwd=repo,check=True)
subprocess.run(['git','add','scripts/a6000/control/capacity-bc66'],cwd=repo,check=True)
subprocess.run(['git','-c','user.name=Hermes Developer','-c','user.email=developer@hermes.local','commit','-m','Archive read-only bc66 capacity audit and exact multi-scene proposal controls'],cwd=repo,check=True)
subprocess.run(['git','push','origin','capacity-bc66-t_07c283e2'],cwd=repo,check=True)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
assert subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,text=True).split()[0]==head
print('PUBLICATION='+head)
