#!/usr/bin/env python3
"""Validate/resolve a declarative contract on CPU. Never execute any stage."""
import argparse
import ast
import json
from pathlib import Path, PurePosixPath
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from scripts.curated_refpano import plan, LAYOUT

STAGES = (
    ('stage_1_t2p', 'gen_refpano.py'),
    ('stage_2_panodepth', 'gen_panodepth.py'),
    ('stage_3_autolayering', 'gen_autolayering.py'),
    ('stage_4_layerdata', 'gen_layerdata.py'),
    ('stage_5_sr', 'pasd/run_layers_pasd.py'),
    ('stage_6_traindata', 'gen_traindata.py'),
    ('stage_7_gs', 'run_layerpano.py'),
    ('stage_8_render360', 'rendering/render_video_360.py'),
    ('stage_9_renderzigzag', 'rendering/render_video_zigzag.py'),
)
STATUS = 'declarative_only_adapters_not_implemented'
PATH_ARGS = (
    {'--save_dir': '{stage_dir}', '--prompt': '{prompt}', '--lora_path': '{lora_path}', '--seed': '{seed}'},
    {'--save_dir': '{stage_dir}', '--input_path': '{stage_1_t2p}/rgb.png', '--depth_model': '{depth_model}'},
    {'--input_dir': '{stage_dir}', '--scene_type': '{scene_type}'},
    {'--base_dir': '{stage_dir}/layering', '--lora_path': '{lora_path}', '--seed': '{seed}'},
    {'--inputs_dir': '{stage_dir}/layering'},
    {'--save_dir': '{stage_dir}', '--layerpano_dir': '{stage_5_sr}/layering', '--depth_model': '{depth_model}', '--sr': True},
    {'--input_dir': '{stage_6_traindata}', '--save_dir': '{stage_dir}'},
    {'--save_dir': '{stage_dir}/scene', '--elevation': '{elevation}'},
    {'--save_dir': '{stage_dir}/scene'},
)


def relative(path):
    if (not isinstance(path, str) or not path or '\\' in path
            or PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts):
        raise ValueError(f'Unsafe stage-relative path: {path!r}')
    return path


def native_flags(entrypoint):
    """Read argparse declarations without importing GPU modules."""
    flags = {}
    for node in ast.walk(ast.parse((REPO / entrypoint).read_text())):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'add_argument'):
            continue
        opts = {k.arg: k.value for k in node.keywords}
        flag_type = opts.get('type')
        action = opts.get('action')
        kind = ('bool' if isinstance(action, ast.Constant) and action.value == 'store_true'
                else flag_type.id if isinstance(flag_type, ast.Name) else 'str')
        choices = ast.literal_eval(opts['choices']) if 'choices' in opts else None
        for arg in node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith('--'):
                flags[arg.value] = (kind, choices)
    return flags


def validate(config_path, select=None):
    path = Path(config_path).resolve()
    cfg = json.loads(path.read_text())
    fields = {'schema', 'status', 'layout', 't2p_config', 'phase1_stages', 'defaults', 'stages'}
    if not isinstance(cfg, dict) or set(cfg) != fields:
        raise ValueError('Unexpected/missing pipeline config fields')
    if (type(cfg['schema']) is not int or cfg['schema'] != 1 or cfg['status'] != STATUS
            or cfg['layout'] != LAYOUT or cfg['phase1_stages'] != ['stage_1_t2p']):
        raise ValueError('Invalid schema/status/layout/phase1: only T2P is executable')
    relative(cfg['t2p_config'])
    defaults = cfg['defaults']
    if (not isinstance(defaults, dict) or set(defaults) != {'depth_model', 'sr', 'elevation', 'cwd', 'adapter_policy'}
            or defaults['depth_model'] not in ('DepthAnythingv2', 'zoedepth')
            or defaults['sr'] is not True or defaults['cwd'] != 'repo_root'
            or defaults['adapter_policy'] != 'copy_inputs_to_new_stage_never_mutate_previous'
            or not isinstance(defaults['elevation'], str)):
        raise ValueError('Invalid defaults; v1 contract describes SR-enabled branch only')
    try:
        int(defaults['elevation'])
    except ValueError as exc:
        raise ValueError('elevation must be an integer string') from exc
    stages = cfg['stages']
    if not isinstance(stages, list) or [(s.get('id'), s.get('entrypoint')) for s in stages] != list(STAGES):
        raise ValueError('Stage map differs from audited native sequence')
    prior = set()
    flags_by_entry = {entry: native_flags(entry) for _, entry in STAGES}
    stage_fields = {'id', 'entrypoint', 'depends_on', 'reads', 'prepare', 'native_args', 'writes', 'adapter'}
    for pos, stage in enumerate(stages):
        if set(stage) != stage_fields:
            raise ValueError('Unexpected/missing stage fields')
        deps = stage['depends_on']
        if not isinstance(deps, list) or any(d not in prior for d in deps) or len(set(deps)) != len(deps):
            raise ValueError('Dependency must refer to an earlier stage exactly once')
        for key in ('reads', 'prepare', 'writes'):
            if not isinstance(stage[key], list):
                raise ValueError(f'{key} must be a list')
        for read in stage['reads']:
            if set(read) != {'stage', 'path'} or read['stage'] not in deps:
                raise ValueError('Read must declare a stage dependency')
            relative(read['path'])
        if set(deps) != {r['stage'] for r in stage['reads']}:
            raise ValueError('Dependencies and read sources differ')
        for prep in stage['prepare']:
            if (set(prep) != {'stage', 'path', 'to', 'mode'}
                    or {'stage': prep['stage'], 'path': prep['path']} not in stage['reads']
                    or prep['mode'] not in ('copytree', 'copy_glob')):
                raise ValueError('Invalid stage-local copy declaration')
            relative(prep['to'])
        for output in stage['writes']:
            relative(output)
        if not stage['writes'] or not isinstance(stage['native_args'], dict) or not isinstance(stage['adapter'], str):
            raise ValueError('Missing outputs/arguments/adapter status')
        flags = flags_by_entry[stage['entrypoint']]
        if not set(stage['native_args']) <= flags.keys():
            raise ValueError('Unknown native CLI flag')
        if any(stage['native_args'].get(k) != v for k, v in PATH_ARGS[pos].items()):
            raise ValueError('Native path/identity argument differs from audited contract')
        prior.add(stage['id'])
    # These are semantic I/O couplings, not merely legal argparse spellings.
    if (stages[5]['native_args'].get('--sr') is not True
            or stages[5]['depends_on'] != ['stage_5_sr']
            or stages[5]['native_args'].get('--layerpano_dir') != '{stage_5_sr}/layering'):
        raise ValueError('SR input/flag dependency mismatch')
    if stages[2]['native_args'].get('--scene_type') != '{scene_type}':
        raise ValueError('scene_type must come from source metadata')
    for i in (2, 3, 4, 7, 8):
        if not stages[i]['prepare']:
            raise ValueError('Native in-place writer requires stage-local preparation')
    batch = plan(path.parent / cfg['t2p_config'])
    samples = batch['identity']['samples']
    if select is not None:
        samples = [s for s in samples if s['index'] == select]
        if not samples:
            raise ValueError('Selected index is not a photorealistic sample')
    resolved = []
    for sample in samples:
        sample_dir = Path(batch['method_root']) / f"photorealistic/index_{sample['index']:04d}"
        context = dict(defaults, **sample, lora_path=batch['identity']['lora_path'])
        context.update({sid: str(sample_dir / sid) for sid, _ in STAGES})
        records = []
        for stage in stages:
            context['stage_dir'] = context[stage['id']]
            values = {}
            for flag, value in stage['native_args'].items():
                values[flag] = value.format_map(context) if isinstance(value, str) else value
            for flag, value in values.items():
                kind, choices = flags_by_entry[stage['entrypoint']][flag]
                if kind == 'bool':
                    valid = type(value) is bool
                elif kind in ('int', 'float'):
                    try:
                        {'int': int, 'float': float}[kind](value)
                        valid = not isinstance(value, bool)
                    except (ValueError, TypeError):
                        valid = False
                else:
                    valid = isinstance(value, str)
                if not valid or (choices is not None and value not in choices):
                    raise ValueError(f'Invalid native argument: {flag}')
            entry = stage['entrypoint']
            argv = (['python', '-m', entry[:-3].replace('/', '.')]
                    if entry.startswith('rendering/') else ['python', entry])
            for flag, value in values.items():
                if type(value) is bool:
                    if value:
                        argv.append(flag)
                else:
                    argv.extend([flag, str(value)])
            records.append(dict(id=stage['id'], stage_dir=context['stage_dir'],
                                argv_reference_only=argv,
                                reads=[dict(stage=r['stage'], path=str(Path(context[r['stage']]) / r['path'])) for r in stage['reads']],
                                writes=[str(Path(context['stage_dir']) / p.replace('{elevation}', defaults['elevation'])) for p in stage['writes']],
                                prepare=stage['prepare'], adapter=stage['adapter']))
        resolved.append(dict(index=sample['index'], scene_type=sample['scene_type'], stages=records))
    return dict(status=STATUS, executable_stages=['stage_1_t2p'], selected_count=len(samples),
                method_root=batch['method_root'], samples=resolved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--select', type=int)
    args = parser.parse_args()
    print(json.dumps(validate(args.config, args.select), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
