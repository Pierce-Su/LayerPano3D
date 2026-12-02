#!/usr/bin/env python3
"""Config-driven text-only refpano batch; reuse the native resident loader."""
import argparse
import fcntl
import hashlib
import importlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
SCHEMA = 2
LAYOUT = 'GEN-OUTPUT-001/v1'
METHOD = 'LayerPano3D'
T2P = 'stage_1_t2p'
NATIVE = dict(height=720, width=1440, steps=50, guidance=7, blend_extend=2,
              saved_size=[2048, 1024], precision='bfloat16', cpu_offload=True,
              vae_tiling=True, model='black-forest-labs/FLUX.1-dev')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def save_json(path, value):
    temp = path.with_suffix('.tmp')
    with temp.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    temp.replace(path)


def plan(config_path) -> dict:
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text(encoding='utf-8'))
    if set(cfg) != {'metadata', 'source_sha256', 'output_root', 'expected_count',
                    'seed', 'lora_path', 'settings', 'schema', 'layout', 'generation_method'}:
        raise ValueError('Unexpected/missing config fields')
    if (type(cfg['schema']) is not int or cfg['schema'] != SCHEMA
            or cfg['layout'] != LAYOUT or cfg['generation_method'] != METHOD):
        raise ValueError('Incompatible schema/layout; legacy outputs are not migrated. Use a new root')
    if type(cfg['expected_count']) is not int or cfg['expected_count'] <= 0:
        raise ValueError('expected_count must be a positive integer')
    for key in ('metadata', 'output_root', 'lora_path'):
        if not isinstance(cfg[key], str) or not cfg[key].strip():
            raise ValueError(f'{key} must be a nonempty path string')
    if cfg['settings'] != NATIVE:
        raise ValueError('Only native refpano quality settings are supported')
    if type(cfg['seed']) is not int or not 0 <= cfg['seed'] < 2**63:
        raise ValueError('seed must be an integer in [0, 2**63)')
    def resolve(value):
        return (config_path.parent / value).resolve()
    metadata = resolve(cfg['metadata'])
    if digest(metadata) != cfg['source_sha256']:
        raise ValueError('Source metadata SHA256 mismatch')
    records = json.loads(metadata.read_text(encoding='utf-8'))['samples']
    samples, seen = [], set()
    for record in records:
        if 'photorealistic' not in record:
            continue
        photo = record['photorealistic']
        idx, prompt, original = record['index'], photo['prompt'], photo['original_path']
        if type(idx) is not int or not 0 <= idx <= 9999 or idx in seen:
            raise ValueError('Invalid/duplicate selected index')
        seen.add(idx)
        parts = original.split('/')
        if (len(parts) < 4 or parts[:2] != ['static', 'photorealistic']
                or parts[2] not in ('indoor', 'outdoor')
                or record['scene_type'] != parts[2]):
            raise ValueError('original_path/scene_type mismatch')
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError('Empty/non-string nested prompt')
        samples.append(dict(index=idx, variant='photorealistic', original_path=original,
                            scene_type=parts[2], prompt=prompt, seed=cfg['seed'],
                            output=f'photorealistic/index_{idx:04d}/{T2P}/rgb.png'))
    samples.sort(key=lambda s: s['index'])
    if len(samples) != cfg['expected_count'] or not samples:
        raise ValueError('Selected count differs from expected_count')
    root = resolve(cfg['output_root'])
    # Never put generated data inside the source assets directory.
    if root == metadata.parent or metadata.parent in root.parents:
        raise ValueError('output_root must be outside source assets')
    lora = resolve(cfg['lora_path'])
    identity = dict(schema=SCHEMA, layout=LAYOUT, generation_method=METHOD,
                    source_sha256=cfg['source_sha256'], settings=NATIVE,
                    lora_path=str(lora), samples=samples,
                    code_sha256={name: digest(REPO / name) for name in
                                 ('scripts/curated_refpano.py', 'gen_refpano.py',
                                  'src/pipeline_flux.py', 'scripts/curated_runtime.py')})
    return dict(output_root=str(root), method_root=str(root / METHOD),
                metadata=str(metadata), identity=identity)


def validate_image(path):
    from PIL import Image
    with Image.open(path) as image:
        image.load()
        if image.format != 'PNG' or image.size != (2048, 1024):
            raise ValueError(f'Invalid refpano format/size: {path}')


def run(batch, select=None, module_loader=importlib.import_module):
    """Injected loader is for CPU tests, never a synthetic production fallback."""
    output_root = Path(batch['output_root'])
    # Detect old flat layout before creating even the method directory.
    if ((output_root / 'manifest.json').exists()
            or any(output_root.glob('photorealistic_*'))):
        raise ValueError('Incompatible legacy layout; no migration/adoption. Use a new output root')
    root = Path(batch['method_root'])
    identity = dict(batch['identity'])
    # Bind actual local weights as well as requested path before model import.
    identity['lora_sha256'] = digest(identity['lora_path'])
    samples = identity['samples']
    if select is not None and select not in {s['index'] for s in samples}:
        raise ValueError('Selected index is not a photorealistic sample')
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.batch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest_path = root / 'manifest.json'
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            if (manifest.get('identity', {}).get('schema') != SCHEMA
                    or manifest.get('identity', {}).get('layout') != LAYOUT):
                raise ValueError('Incompatible manifest schema/layout; use a new output root')
            if manifest['identity'] != identity:
                raise ValueError('Manifest identity mismatch; use a new output root')
        else:
            if set(p.name for p in root.iterdir()) != {'.batch.lock'}:
                raise ValueError('Unmanifested output root; refuse adoption/overwrite')
            manifest = dict(identity=identity, completed={})
            save_json(manifest_path, manifest)
        known = {s['output'] for s in samples}
        if not set(manifest['completed']) <= known:
            raise ValueError('Unknown completed sample')
        # Validate every completion before loading anything, even under --select.
        for sample in samples:
            output = root / sample['output']
            if sample['output'] in manifest['completed']:
                if digest(output) != manifest['completed'][sample['output']]:
                    raise ValueError(f'Output SHA256 mismatch: {output}')
                validate_image(output)
            elif output.parent.parent.exists():
                raise ValueError(f'Unrecorded/partial output; refuse overwrite: {output.parent}')
        pending = [s for s in samples if s['output'] not in manifest['completed']
                   and (select is None or s['index'] == select)]
        if not pending:
            print('Verified resume: no pending selected samples; model not imported')
            return
        # Hard fail offline rather than silently downloading weights.
        import os
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['TRANSFORMERS_OFFLINE'] = '1'
        native = module_loader('gen_refpano')
        native.load_models(SimpleNamespace(lora_path=identity['lora_path']))
        for sample in pending:
            output = root / sample['output']
            output.parent.mkdir(parents=True, exist_ok=False)
            native.run_sample(SimpleNamespace(lora_path=identity['lora_path'],
                              save_dir=str(output.parent), seed=sample['seed'],
                              prompt=sample['prompt']))
            validate_image(output)
            manifest['completed'][sample['output']] = digest(output)
            save_json(manifest_path, manifest)
            print(f"Completed {sample['index']}: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--select', type=int, help='One original metadata index')
    args = parser.parse_args()
    batch = plan(args.config)
    if args.select is not None and args.select not in {s['index'] for s in batch['identity']['samples']}:
        parser.error('Selected index is not a photorealistic sample')
    if args.plan:
        selected = [s for s in batch['identity']['samples'] if args.select is None or s['index'] == args.select]
        print(json.dumps(dict(batch, selected_count=len(selected), selected=selected), ensure_ascii=False, indent=2))
    else:
        run(batch, args.select)


if __name__ == '__main__':
    main()
