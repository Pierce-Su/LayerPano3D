"""Candidate-only source adapter; original worker/protocol remains untouched."""
import importlib.util
import json
from pathlib import Path
import native_pilot as n
import fault_continuation as fault
import capacity_continuation as capacity


def serve(config_path):
    config = json.loads(Path(config_path).read_text())
    root = Path(config['source_root'])
    previous = root/'campaign_backup.pre-fault.py'
    if n.sha(previous) != config['predecessor_module_sha256']:
        raise RuntimeError('Backup predecessor changed')
    spec = importlib.util.spec_from_file_location('predecessor_campaign_backup', previous)
    if spec is None or spec.loader is None:
        raise RuntimeError('Backup predecessor cannot be loaded')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    batch = Path(config['batch'])
    if module.BATCH != batch or module.IDENTITY != fault.ORIGINAL_IDENTITY:
        raise RuntimeError('Backup scope changed')
    setattr(module, 'catalog', lambda target=batch: capacity.catalog(target, config['plan'], config['identity']))
    module.serve(root)
