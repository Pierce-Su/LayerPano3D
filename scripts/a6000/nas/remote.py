import subprocess,shlex,json
from pathlib import Path
BASE=['/home/pierce/vast-ssh-workflow/vast-ssh','--config','/home/pierce/.config/vast-ssh/config.json','--non-interactive','--id','65255216','--','bash','-lc']
def run(cmd):
 r=subprocess.run(BASE+[cmd],text=True,capture_output=True);print(r.stdout);print(r.stderr);r.check_returncode();return r.stdout
def py(code):return run('python3 -c '+shlex.quote(code))
if __name__=='__main__':
 import sys
 if sys.argv[1]=='fetch':
  paths=sys.argv[2:];out=py('import json;from pathlib import Path;print("FILES_JSON="+json.dumps({p:Path(p).read_text() for p in '+repr(paths)+'}))')
  data=json.loads(next(x[len('FILES_JSON='):] for x in out.splitlines() if x.startswith('FILES_JSON=')))
  for p,text in data.items():
   dest=Path('upstream')/p.lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text)
 else:run(sys.argv[1])
