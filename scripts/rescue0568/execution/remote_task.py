import subprocess,shlex,json,sys,base64,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=['/home/pierce/vast-ssh-workflow/vast-ssh','--config','/home/pierce/.config/vast-ssh/config.json','--non-interactive','--id','65255216','--','bash','-lc']
def remote(code,name):
    payload=base64.b64encode(zlib.compress(code.encode())).decode()
    cmd="python3 -c "+shlex.quote("import zlib,base64;exec(zlib.decompress(base64.b64decode("+repr(payload)+")))")
    p=subprocess.run(BASE+[cmd],capture_output=True,text=True,timeout=145)
    (ROOT/(name+'.log')).write_text(p.stdout+'\nSTDERR\n'+p.stderr)
    print('exit',p.returncode);print(p.stdout[:28000]);print(p.stderr)
    p.check_returncode()
    return p.stdout
if __name__=='__main__':
    remote((ROOT/sys.argv[1]).read_text(),sys.argv[1])
