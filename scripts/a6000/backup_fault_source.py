"""Source-side compatibility shim; never replaces/restarts white backup worker.

Forced command path and credential unchanged. Only catalog gains pinned successor
lineage. Freeze/pull/verify and frozen manifests use exact archived predecessor.
"""
import importlib.util
import json
from pathlib import Path
import sys
import fault_continuation as f
import native_pilot as n


def serve(config_path):
    config = json.loads(Path(config_path).read_text())
    root = Path(config['source_root'])
    previous = root/'campaign_backup.pre-fault.py'
    if n.sha(previous) != config['predecessor_module_sha256']:
        raise RuntimeError('Backup predecessor implementation changed')
    spec = importlib.util.spec_from_file_location('predecessor_campaign_backup',previous)
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    batch = Path(config['batch'])
    if module.BATCH != batch or module.IDENTITY != f.ORIGINAL_IDENTITY:
        raise RuntimeError('Backup scope changed')
    module.catalog = lambda target=batch: f.catalog(target, config['plan'], config['identity'])
    # Source requests retain the exact existing forced-command protocol checks.
    module.serve(root)

if __name__=='__main__':
    if sys.argv[1:] and len(sys.argv)==2:serve(sys.argv[1])
    else:raise SystemExit('one fixed local config required')
