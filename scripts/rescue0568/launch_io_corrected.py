"""Correct verified pre-inference checkpoint I/O mapping; preserve failed attempt.
No model retry after sampling, no seed/output selection. Refuses any prior model
output or any different failure. Author source remains byte-identical.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import full_rescue as f


def map_existing(source,dest):
    if dest.is_dir() and source.is_dir():
        for child in source.iterdir(): map_existing(child,dest/child.name)
    elif dest.exists() or dest.is_symlink():
        if dest.is_file() and source.is_file() and f.e.sha(dest)==f.e.sha(source): return
        raise RuntimeError('Existing path conflicts with model reference: '+str(dest))
    else:
        dest.symlink_to(source.resolve())


def main():
    failed=f.ROOT
    previous=json.loads((failed/'logs/layerdata/exit.json').read_text())
    assert previous['actual_child_os_exit']==1
    log=(failed/'logs/layerdata/stdout.log').read_text()
    assert "FileNotFoundError: [Errno 2] No such file or directory: 'checkpoints/sam_vit_h_4b8939.pth'" in log
    assert json.loads((failed/'state.json').read_text())['completed']==[]
    actual=f.e.inventory(failed/'data/layering')
    expected={str(failed/'data/layering'/rel):dict(bytes=src.stat().st_size,sha256=f.e.sha(src)) for rel,src in f.cached_inputs().items()}
    assert actual==expected, 'Any generated output or changed mask prohibits corrective relaunch'
    # Git tracks placeholder directories; ln -s TARGET checkpoints previously made
    # a nested checkpoints/checkpoints link. Map only missing existing model paths.
    for source in (f.e.PRODUCTION/'checkpoints').iterdir():
        map_existing(source,f.CHECKOUT/'checkpoints'/source.name)
    for name in ('sam_vit_h_4b8939.pth','depth_anything_v2_vitl.pth','pano_lora_720*1440_v1.safetensors'):
        assert (f.CHECKOUT/'checkpoints'/name).is_file()
    receipt=Path('/workspace/rescue-sand-mountain-full-0568-t_118fbaaf-io-corrected-launch.json')
    outer=Path('/workspace/rescue-sand-mountain-full-0568-t_118fbaaf-io-corrected.log')
    assert not receipt.exists() and not outer.exists()
    with outer.open('x') as log:
        child=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--child'],stdout=log,stderr=subprocess.STDOUT)
        f.b.save(receipt,dict(launcher_pid=os.getpid(),driver_pid=child.pid,utc=f.utc(),status='running',log=str(outer),reason='Verified no sampling; fix existing checkpoint I/O only; failed attempt preserved'))
        rc=child.wait()
    f.b.save(receipt,dict(launcher_pid=os.getpid(),driver_pid=child.pid,utc=f.utc(),status='exited',actual_driver_os_exit=rc,log=str(outer)))
    subprocess.run(['env','-u','LD_LIBRARY_PATH','tmux','wait-for','-S',f.EVENT+'-io-corrected'],check=False)
    return rc


if __name__=='__main__':
    if '--child' in sys.argv:
        f.ROOT=f.ROOT/'io-corrected-run'
        sys.exit(f.main(True))
    sys.exit(main())
