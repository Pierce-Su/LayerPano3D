"""Run only under exclusive original batch lock, with native queue paused."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import time
import traceback
import compact_storage as c


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--scenes',nargs='+',required=True);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();start=time.monotonic()
    result: dict = dict(pid=os.getpid(),status='running',started_monotonic=start,scenes=[],free_before=shutil.disk_usage(a.root).free)
    c.save(a.report,result)
    with (a.root/'.batch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            for name in a.scenes:
                if not name.startswith('index_') or not name[6:].isdigit():raise RuntimeError('Bad scene selector')
                scene=a.root/'LayerPano3D/photorealistic'/name
                if not scene.exists():scene=a.root/'photorealistic'/name
                if not scene.exists() or list(scene.rglob('*KEEP*')):raise RuntimeError('Missing scene or KEEP policy')
                item=c.migrate(scene);item['scene']=name;result['scenes'].append(item)
                result['updated_monotonic']=time.monotonic();c.save(a.report,result)
            result.update(status='verified',exit=0)
        except Exception as e:
            result.update(status='failed',exit=1,error=repr(e),traceback=traceback.format_exc())
            raise
        finally:
            result.update(ended_monotonic=time.monotonic(),wall_seconds=time.monotonic()-start,free_after=shutil.disk_usage(a.root).free)
            c.save(a.report,result)
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
