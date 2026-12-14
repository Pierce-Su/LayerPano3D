"""Publish exercised run625 controls and compact evidence; never alter runtime pin."""
import hashlib,json,shutil,subprocess,zipfile
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'capacity-3520-execution';repo=R/'offload-repo';dest=repo/'scripts/a6000/control/capacity-3520-v2-execution'
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
result=json.loads((E/'collector-result.json').read_text());events=[json.loads(s) for s in (E/'collector-timing.jsonl').read_text().splitlines()];complete=[e for e in events if e['event']=='manifest-complete'];last=events[-1];meta=json.loads((E/'white-accepted-metadata.json').read_text());source=json.loads((E/'fresh-source-hash.json').read_text());final=json.loads((E/'final-source.json').read_text())
assert result['status']=='timeout' and result['snapshot_valid'] is False
assert len(complete)==10 and last['files']==4042 and last['bytes']==48299128494
assert len(final['state']['completed'])==56 and len(final['state']['pending'])==11 and len(final['state']['failed'])==1
assert final['all7074_candidates_exist'] and final['active_source_unchanged'] and final['keys_unchanged']
assert not final['delete_ledger'] and not final['launch_intent'] and not final['one_shot_consumed']
latest=sorted(E.glob('hash-processes-*.json'))[-1];assert json.loads(latest.read_text())['processes']==[]
summary=dict(task='t_07c283e2',run=625,campaign_complete=False,status='BLOCKED ON PM bounded verification/freshness decision; original900s gate failed CLOSED',runtime_commit='ab57ae5b0560109a594749b3a4d248b553723e5b',plan_identity='42cb6b8b08f9954ae9db24814420ace99f170790e939dcc7f0529f6821e867b0',exact_candidate_sha256='adf9979e6696b730aca9aba95ea9230027180d673017ee7d2ea92e9b525de1ab',collector=result,completed_manifests=len(complete),full_manifest_bytes=sum(v['bytes'] for v in complete),full_manifest_files=sum(v['files'] for v in complete),last_received_progress=last,all_pin_count=38,all_files=meta['total_files'],all_bytes=meta['total_bytes'],last_observed_Bps=last['bytes']/last['elapsed'],linear_fullhash_seconds_estimate=meta['total_bytes']/(last['bytes']/last['elapsed']),required_content_Bps_for900=meta['total_bytes']/900,source_hash=dict(files=source['files'],bytes=source['bytes'],elapsed=source['elapsed'],preflight_seconds=source['preflight_seconds'],sizeSHA=source['sizeSHA']),free_bytes=final['free_bytes'],completed=56,method_failed=1,pending=11,maximum_successes=67,immutable_staged=True,inert_sidecars_staged=27,active_source_shim_unchanged=True,keys_unchanged=True,white_owner=3244935,watchdog_binding_unchanged=True,all_candidates_retained=True,delete_count=0,launch_count=0,signals=0,NAS_snapshot_installed=False,full_NAS_gate_pass=False,installed_full_URI_verification_pass=False,one_shot_consumed=False,orphan_readers_observed=[3850487,3855338],hash_processes_final=[],NAS_retries_this_run=0,regressions='Reviewer624 independently ran166+3 PASS; unchanged pinned runtime; not rerun in625',new_helpers='5 actual exercised Python helpers plus this publication helper; syntax checked',decision_required='PM explicitly choose bounded campaign-only longer full-verification validity horizon (suggest7200s including source/delete/launch and final stability) or bounded per-manifest hashing+final all-file stability; existing900s policy NOT changed. No oldPID signals required; no collectors remain.')
(E/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True))
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()=='dec5037d5eecd97f6a26ffd4bf0d997b11b20e24'
assert not subprocess.check_output(['git','diff','HEAD','--binary'],cwd=repo)
dest.mkdir(parents=True,exist_ok=False)
names=['execute3520.py','stage3520_metadata.py','hash3520_source.py','inspect3520_hash.py','final3520_audit.py','publish3520_execution.py']
for name in names:shutil.copy2(R/name,dest/name)
(dest/'README.md').write_text('Executed run625 task-local operational archive, not portable production entrypoints. Requires original approved SSH helpers from task workspace. Runtime remains immutable ab57ae5, plan42cb6b8, exact7074payload candidate adf9979. Named capacity-3520-v2 runtime and inert sidecars were staged and read back; active source shim/white worker/key/native settings remained unchanged. Real ALL38NAS full-hash timed out850.004s:10complete manifests,4042files48.299GB last progress. NO valid snapshot, deletion, launch, or one-shot consumption. Full source10044files124.162GB sizeSHA PASS115.289s; final boundary56+failed0568+11pending before0833GS unchanged. Original900s policy was NOT relaxed. The proposed7200s or segmented-stability alternative is ONLY a PM decision request, not implemented/authorized. Earlier expired collectors were observed; final allowlisted white/proc scan found none, no remote signals used. Evidence/summary.json and inventory are exact measured results. Never replay stage or collector; reconcile installed state first.\n')
evidence=dest/'evidence';evidence.mkdir()
for q in sorted(E.glob('*.json')):
 if q.name in ('collector.stdout.json',):continue
 shutil.copy2(q,evidence/q.name)
shutil.copy2(E/'collector-timing.jsonl',evidence/'collector-timing.jsonl')
for q in sorted(R.glob('capacity-3520-execution-*.log')):shutil.copy2(q,evidence/q.name)
subprocess.run(['python','-m','py_compile',*[str(dest/n) for n in names]],check=True)
# Explicit allowlist avoids bytecode, bundles, unrelated untracked files.
paths=[str((dest/n).relative_to(repo)) for n in names+['README.md']]+[str(q.relative_to(repo)) for q in sorted(evidence.iterdir())]
inventory={str(q.relative_to(dest)):dict(bytes=q.stat().st_size,sha256=h(q)) for q in sorted(dest.rglob('*')) if q.is_file() and '__pycache__' not in q.parts}
inv=dest/'inventory.json';inv.write_text(json.dumps(inventory,indent=2,sort_keys=True));paths.append(str(inv.relative_to(repo)))
subprocess.run(['git','add','--',*paths],cwd=repo,check=True)
subprocess.run(['git','diff','--cached','--check'],cwd=repo,check=True)
subprocess.run(['git','-c','user.name=Hermes Developer','-c','user.email=developer@hermes.local','commit','-m','Archive executed3520 staging and measured fail-closed NAS timeout evidence'],cwd=repo,check=True)
subprocess.run(['git','push','origin','capacity-bc66-t_07c283e2'],cwd=repo,check=True)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip();remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/capacity-bc66-t_07c283e2'],cwd=repo,text=True).split()[0];assert head==remote
publication=dict(archive_commit=head,runtime_commit=summary['runtime_commit'],branch='capacity-bc66-t_07c283e2',remote_exact=True,url='https://github.com/Pierce-Su/LayerPano3D/tree/'+head+'/scripts/a6000/control/capacity-3520-v2-execution',files=len(inventory))
(E/'publication.json').write_text(json.dumps(publication,indent=2))
archive=R/'capacity-3520-execution-handoff.zip'
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
 for q in sorted(dest.rglob('*')):
  if q.is_file() and '__pycache__' not in q.parts:z.write(q,str(q.relative_to(dest)))
 z.write(E/'publication.json','publication.json')
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for rel,info in inventory.items():
  data=z.read(rel);assert len(data)==info['bytes'] and hashlib.sha256(data).hexdigest()==info['sha256']
print(json.dumps(dict(publication=publication,artifact=str(archive),bytes=archive.stat().st_size,sha256=h(archive),verified_inventory_files=len(inventory),summary=summary),indent=2))
