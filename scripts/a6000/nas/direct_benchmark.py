"""Read-only real direct authentication/protocol negative and 2-stream probe."""
from direct_inspect import white
from deploy_direct import W,pack
code=f'''from pathlib import Path
import sys,subprocess,json,time,concurrent.futures,hashlib
root=Path({W!r});sys.path.insert(0,str(root));import direct_pull as d
argv=d.ssh_argv(root)
results=[]
for command,req in [('cat /etc/passwd',b'{{}}\\n'),('layerpano-pull-v1',b'{{"mode":"pull","indices":[-1]}}\\n')]:
 r=subprocess.run(argv[:-1]+[command],input=req,capture_output=True,timeout=30)
 assert r.returncode!=0 and not r.stdout
 results.append(dict(command=command,exit=r.returncode,stdout_bytes=len(r.stdout)))
# Wrong pinned alias must fail closed without command execution.
bad=list(argv);bad[bad.index('HostKeyAlias=vast-instance-65255216')]='HostKeyAlias=layerpano-untrusted-negative-fixture'
r=subprocess.run(bad,input=b'{{}}\\n',capture_output=True,timeout=30)
assert r.returncode==255 and not r.stdout
results.append(dict(wrong_pin_exit=r.returncode))
entries=json.loads((root/'manifest.json').read_text());i=max(range(len(entries)),key=lambda i:entries[i]['bytes'])
def probe(n):
 with (root/f'probe2-{{n}}.stderr').open('ab') as err:
  p=d.request(root,'probe',[i],err);b=p.stdout.read(33554433);rc=p.wait(timeout=30)
  assert rc==0 and len(b)==33554432
  return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
start=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:reports=list(pool.map(probe,range(2)))
elapsed=time.monotonic()-start
assert reports[0]['sha256']==reports[1]['sha256']==json.loads((root/'probe.json').read_text())['sha256']
report=dict(negative_tests=results,connections=2,bytes=sum(r['bytes'] for r in reports),elapsed_seconds=elapsed,bytes_per_second=sum(r['bytes'] for r in reports)/elapsed,sha256=reports[0]['sha256'])
d.save(root/'probe2.json',report);print(json.dumps(report))
'''
white(pack(code),timeout=480)
