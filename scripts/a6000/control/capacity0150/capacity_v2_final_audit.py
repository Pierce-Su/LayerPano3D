import json
from pathlib import Path
import capacity_v2_audit as audit
root=Path(__file__).resolve().parent
old=json.loads((root/'capacity-v2/source-boundary.json').read_text())
audit.OUT=root/'capacity-v2/final'
audit.main()
new=json.loads((audit.OUT/'source-boundary.json').read_text())
assert old['state']==new['state'] and old['exit']==new['exit']
assert old['failed_inventory']==new['failed_inventory']
assert old['scenes']==new['scenes']
assert all(v==new['files'][p] for p,v in old['files'].items())
print('FINAL_STATE_RECEIPTS_FAILED_TREE_UNCHANGED=True')
