"""Read-only allowlisted white hash-process/IO diagnosis, no signals."""
import contextlib,io,json
from direct_inspect import white
from deploy_direct import pack
from pathlib import Path
code='''from pathlib import Path
import json,time,os
result=[]
for proc in Path('/proc').glob('[0-9]*'):
 try:
  args=(proc/'cmdline').read_bytes().split(b'\\0')
  if not args or b'python' not in args[0] or b'-c' not in args:continue
  code=args[args.index(b'-c')+1]
  if b'boundary.attest(json.load(sys.stdin)' not in code:continue
  fds=[]
  for p in (proc/'fd').iterdir():
   try:
    target=str(p.readlink())
    if target.startswith('/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/'):
     fds.append(dict(fd=p.name,path=target,fdinfo=(proc/'fdinfo'/p.name).read_text()))
   except OSError:pass
  io={line.split(':')[0]:int(line.split(':')[1]) for line in (proc/'io').read_text().splitlines()}
  stat=(proc/'stat').read_text().split()
  result.append(dict(pid=int(proc.name),parent_pid=int(stat[3]),state=stat[2],utime_ticks=int(stat[13]),stime_ticks=int(stat[14]),start_ticks=int(stat[21]),io=io,open_campaign_files=fds,argv_redacted=True))
 except (OSError,ValueError,IndexError):pass
print('HASH_PROCESSES='+json.dumps(dict(utc=time.time(),uptime=Path('/proc/uptime').read_text(),clock_ticks=os.sysconf('SC_CLK_TCK'),processes=result,signals=0)))
'''
with contextlib.redirect_stdout(io.StringIO()):raw=white(pack(code),timeout=60)
x=json.loads(next(line[len('HASH_PROCESSES='):] for line in raw.splitlines() if line.startswith('HASH_PROCESSES=')))
p=Path('capacity-3520-execution')/('hash-processes-'+str(int(x['utc']))+'.json');p.write_text(json.dumps(x,indent=2));print(json.dumps(x,indent=2))
