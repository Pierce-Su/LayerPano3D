"""Freeze exact recovery archive, runtime plan and source-only resolver config."""
import copy,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REPO=ROOT/'offload-repo';sys.path.insert(0,str(REPO/'scripts/a6000'))
import native_batch as b
import native_pilot as n
import fault_continuation as f
pre=json.loads((ROOT/'recovery0568-preflight.json').read_text());meta=json.loads((ROOT/'recovery0568-metadata.json').read_text())
obs=json.loads((ROOT/'observation0568-handoff.json').read_text())
old=json.loads(pre['controls']['control/compact-plan.json']['text'])
state=json.loads(pre['controls']['state.json']['text']);exit=json.loads(pre['controls']['compact-driver-exit.json']['text'])
assert b.digest(old)==f.ORIGINAL_IDENTITY
assert state['completed']==obs['completed'];assert [r['index'] for r in pre['pending']]==obs['pending']
assert all(not r['scene_exists'] for r in pre['pending']);assert pre['gpu']=='' and not pre['old_pid_exists']
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/recover0568-t_07c283e2'],cwd=REPO,text=True).split()[0];assert remote==commit
base=Path(old['output'])/'control/fault0568-v1';runtime=base/'runtime'
rows=copy.deepcopy(old['scenes'])
for row in rows:
 if row['index'] in obs['pending']:
  assert next(r['source_sha'] for r in pre['pending'] if r['index']==row['index'])==row['identity']['source_sha256']
  row['identity'].update(repo_head=old['repo_head'],runner_sha256=n.sha(REPO/'scripts/a6000/native_pilot.py'))
  row['native_identity']=b.digest(row['identity'])
assert [r for r in old['scenes'] if r['index'] in obs['pending']]==obs['recovery_proposal']['remaining_rows']
archive=dict(schema='explicit-fault-archive/v1',plan=old,state=state,exit=exit,controls=pre['controls'],failed_files=pre['failed_files'],
             completed_controls=meta['completed_controls'],diagnostic=meta['diagnostic'],successor_rows=rows,
             approval='PM scoped GO exact29;0568ONLY method_failed/no_retained_foreground;no cleanup/offload')
out=ROOT/'recovery0568-deployment-v1';out.mkdir(exist_ok=False)
text=json.dumps(archive,indent=2,sort_keys=True);(out/'archive.json').write_text(text)
modules=set(old['code_sha256'])|{'scripts/a6000/fault_continuation.py','scripts/a6000/backup_fault_source.py','scripts/a6000/observe_fault.py'}
plan=dict(old,schema='native-compact-fault/v1',scenes=rows,resume_identity=f.ORIGINAL_IDENTITY,
          runtime_repo=str(runtime),runtime_commit=commit,
          code_sha256={rel:n.sha(REPO/rel) for rel in sorted(modules)},native_code_sha256=meta['native_code_sha256'],
          fault_continuation=dict(archive=str(base/'archive.json'),archive_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                  completed=obs['completed'],failed=[dict(index=568,reason=f.REASON)],pending=obs['pending']))
f.partition(plan,archive)
identity=b.digest(plan);(out/'plan.json').write_text(json.dumps(plan,indent=2,sort_keys=True))
source='/workspace/outputs/layerpano3d-backup-campaign-t_07c283e2-v1'
config=dict(source_root=source,batch=old['output'],plan=str(base/'plan.json'),identity=identity,
            predecessor_module_sha256=meta['source_module_sha'])
(out/'backup-config.json').write_text(json.dumps(config,indent=2,sort_keys=True))
shim='''"""Pinned source-only0568 successor resolver; white worker/key unchanged."""
import hashlib,json,sys
from pathlib import Path
if sys.argv[1:]!=['source']:raise SystemExit('source-only endpoint')
runtime=Path(RUNTIME)
if hashlib.sha256((runtime/'scripts/a6000/backup_fault_source.py').read_bytes()).hexdigest()!=MODULE_SHA:raise RuntimeError('Source adapter changed')
sys.path.insert(0,str(runtime/'scripts/a6000'))
from backup_fault_source import serve
serve(CONFIG)
'''.replace('RUNTIME',repr(str(runtime))).replace('MODULE_SHA',repr(n.sha(REPO/'scripts/a6000/backup_fault_source.py'))).replace('CONFIG',repr(str(base/'backup-config.json')))
(out/'source-shim.py').write_text(shim)
argv=['/workspace/layerpano3d-a6000/venv/bin/python','-u',str(runtime/'scripts/a6000/native_compact.py'),old['output'],identity,str(base/'plan.json')]
deployment=dict(commit=commit,branch='recover0568-t_07c283e2',identity=identity,base=str(base),runtime=str(runtime),argv=argv,
                process_prefix=' '.join(argv[:3])+' ',launch_path=str(base/'launch.json'),exit_path=str(Path(old['output'])/'control'/('fault-driver-exit-'+identity+'.json')),
                source_root=source,source_old_sha=meta['source_module_sha'],source_new_sha=n.sha(out/'source-shim.py'),
                file_hashes={p.name:n.sha(p) for p in out.iterdir() if p.is_file()},bundle_sha=n.sha(ROOT/'recovery0568-runtime.bundle'))
(out/'deployment.json').write_text(json.dumps(deployment,indent=2,sort_keys=True))
print(json.dumps(dict(identity=identity,commit=commit,pending=obs['pending'],counts=obs['counts'],deployment=str(out)),indent=2))
