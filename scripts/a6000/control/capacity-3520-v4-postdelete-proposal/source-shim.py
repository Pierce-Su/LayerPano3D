import hashlib,sys
from pathlib import Path
if sys.argv[1:]!=["source"]:raise SystemExit("source-only endpoint")
runtime=Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216/control/capacity-3520-v4-postdelete/runtime')
if hashlib.sha256((runtime/"scripts/a6000/backup_capacity_source.py").read_bytes()).hexdigest()!='80241d5029ee88944c96a803e6a727e77e626fcf58139d9c80212165440e2c80':raise RuntimeError("Source adapter changed")
sys.path.insert(0,str(runtime/"scripts/a6000"))
from backup_capacity_source import serve
serve('/workspace/outputs/layerpano3d-vvt-batch70-65255216/control/capacity-3520-v4-postdelete/backup-config.json')
