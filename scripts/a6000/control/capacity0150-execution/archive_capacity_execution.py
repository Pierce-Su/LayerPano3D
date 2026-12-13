"""Archive metadata-only exact execution/retention proof from actual source."""
from execute_capacity import COMMON,E,ROOT,d,run
code=COMMON+'''installed()
paths=['archive.json','plan.json','offload.json','offload-manifest.json','exact-cleanup-candidate.json','backup-config.json','source-shim.py','source-before.py','source-before-config.json','cleanup-result.json','deletion-ledger.jsonl','launch-intent.json','launch.json','snapshot.json']
files={name:dict(text=(base/name).read_text(),sha256=h(base/name),bytes=(base/name).stat().st_size) for name in paths}
assert json.loads(files['cleanup-result.json']['text'])['ledger_sha']==files['deletion-ledger.jsonl']['sha256']
print('ARCHIVED='+json.dumps(dict(files=files,mutation=False,utc=time.time(),runtime=plan['runtime_commit'],native_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=n.REPO,text=True).strip(),native_diff=subprocess.check_output(['git','diff','HEAD','--stat'],cwd=n.REPO,text=True))))
'''
run(code,'ARCHIVED')
