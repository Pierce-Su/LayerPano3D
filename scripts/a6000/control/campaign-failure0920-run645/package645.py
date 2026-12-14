"""Validate and package read-only run645 failure diagnosis; no remote writes."""
import json,hashlib,zipfile,contextlib,io,shutil
from pathlib import Path
from diagnose645 import SOURCE_CODE
from remote import py
from deploy_direct import pack
R=Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()):raw=py(pack(SOURCE_CODE))
s=json.loads(next(l[5:] for l in raw.splitlines() if l.startswith('DIAG=')))
with (R/'run645-source-final.json').open('x') as f:json.dump(s,f,indent=2)
w=json.loads((R/'run645-white-integrity.json').read_text());src=json.loads((R/'run645-source-integrity.json').read_text());initial=json.loads((R/'run645-white-initial.json').read_text())
assert initial['alive'] is False and initial['files']['queue-exit.json']['exit']==1
assert src['manifest']==initial['manifest'] and len(src['results'])==306 and src['all_source_size_sha_stable']
assert w['complete_matches'] and w['completed_files']==256 and w['missing_files']==50
assert len(w['partials'])==2 and all(x['stable'] and x['matches_source_prefix'] for x in src['partials'])
assert len(w['acceptances'])==59 and {a['index'] for a in w['acceptances']}==set(initial['state']['verified'])
assert not w['writers'] and initial['files']['scenes/index_0920/result.json'] is None and initial['files']['scenes/index_0920/acceptance.json'] is None
assert s['state']['identity']=='def1697c916e7deb3ed1d83e499c69bb0d91ac5d4407b9ef1f364b805b0ad1fd'
assert s['state']['pid']==135203 and any(p['pid']==135203 for p in s['processes'])
summary=dict(task_id='t_07c283e2',run=645,campaign_complete=False,remote_mutations=0,relaunches=0,deletions=0,confirmed_worker_failure=True,backup_original_pid=3244935,failed_scene=920,failure_utc=initial['files']['queue-exit.json']['utc'],cause='SSH stream0 remote-host close, receiver EOF/truncation, peer cancellation, scene and queue exit1; deeper remote-close cause unproven',source_files_verified=len(src['results']),source_bytes=w['manifest_bytes'],NAS_published_files_verified=w['completed_files'],NAS_published_bytes=w['completed_bytes'],missing_files=w['missing_files'],missing_whole_file_bytes=w['manifest_bytes']-w['completed_bytes'],preserved_partial_bytes=sum(x['bytes'] for x in w['partials']),both_partial_prefix_sha_match=True,accepted_receipts_preserved=len(w['acceptances']),prior_0003_separate=True,current_generation=s,state_counts=dict(completed=len(s['state']['completed']),failed=len(s['state']['failed']),pending=len(s['state']['pending'])),decision_required='PM bounded successor recovery GO; no original retry or exit removal')
with (R/'run645-summary.json').open('x') as f:json.dump(summary,f,indent=2)
report='''Run645: read-only confirmed NAS campaign failure; NOT campaign completion

Original worker3244935 is absent. queue-exit exit1 at2026-12-14T17:32:50.142306Z,
scene0920 exit1 incoming-truncated at17:32:49.792399Z. Stream0 stderr says
connection closed by remote host. Receiver EOF causes scene failure; the existing
peer cancellation path explains second partial. No source Python error, disk-full,
credential failure or trust mismatch in captured stderr. Deeper remote-close cause
is UNKNOWN, not proven transient network.

Verified by real source and NAS reads:
  Frozen manifests exactly equal;306source files/3814384277bytes sizeSHA+stat PASS.
  256published NAS files/869082277bytes sizeSHA+stat PASS.
  50whole files/2945302000bytes missing.
  2old partials104038400+120094720=224133120bytes stable and prefixSHA PASS.
  Published+partial total1093215397bytes matches observer.
  59existing acceptance receipts preserved;0003 previously verified separately.
  No original worker or0920pull writer. No0920result/acceptance fabricated.

Bounded recovery proposal requiring PM decision BEFORE mutation/relaunch:
  Preserve original failures, state, logs, receipts and both partials.
  Version a successor queue using SAME writer.lock; inherit validated receipts.
  Use a new named0920attempt directory/exact frozen manifest/key/strict host pins.
  Rehash existing256 files; transfer only50missing whole files, ignoring preserved
  partials, then full306source+destinationSHA and independent acceptance.
  Continue serial queue with one writer and SAME watcher binding; no GPU mutation,
  no cleanup, no retired0003exporter, no key replacement/revocation.
  CPU fixtures must cover singlewriter, immutable oldexit/attempt, receipt inheritance,
  missing-only transfer, source/NAS mismatch failclosed, and0568failed terminal state.
  Exactversion review/GO then one launch and actual PID/log/receipt readbacks.
  Never remove exit.json and replay original worker: it resets verified=[] and
  destroys failure provenance. No recovery implementation or deployment in run645.

GPU135203/def1697c was independently read back still running; exact latest state,
model argv/memory/free bytes and counts are in run645-summary.json/current_generation.
No GPU signals, restarts, cleanup, key/trust changes, new watchers or remote writes.
Diagnostic scripts import existing workspace helpers; they are manual evidence
collectors, not production entrypoints. Bulk evidence remains in the ZIP, not Git.
'''
with (R/'run645-README.txt').open('x') as f:f.write(report)
files=['diagnose645.py','integrity645.py','package645.py','run645-white-initial.json','run645-source-initial.json','run645-white-integrity.json','run645-source-integrity.json','run645-source-final.json','run645-summary.json','run645-README.txt']
manifest={n:dict(bytes=(R/n).stat().st_size,sha256=hashlib.sha256((R/n).read_bytes()).hexdigest()) for n in files}
with (R/'run645-inventory.json').open('x') as f:json.dump(manifest,f,indent=2)
z=R/'run645-readonly-failure-diagnosis.zip'
with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:
 for n in files+['run645-inventory.json']:f.write(R/n,n)
with zipfile.ZipFile(z) as f:
 assert f.testzip() is None
 for n,v in manifest.items():assert hashlib.sha256(f.read(n)).hexdigest()==v['sha256']
dest=R/'offload-repo/scripts/a6000/control/campaign-failure0920-run645';dest.mkdir(exist_ok=False)
for n in ['diagnose645.py','integrity645.py','package645.py','run645-README.txt']:shutil.copyfile(R/n,dest/n)
print(json.dumps(dict(summary=summary,archive=str(z),bytes=z.stat().st_size,sha256=hashlib.sha256(z.read_bytes()).hexdigest(),inventory_verified=len(manifest)),indent=2))
