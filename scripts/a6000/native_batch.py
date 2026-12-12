"""Authorized remaining-68 native batch; reuses pilot recipe/validation unchanged.
Plan-only by default. Space pauses exit 75, failures exit 1, completion exit 0.
No deletion, model cancellation, T2P, or automatic partial-model replay.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
import native_pilot as native

OUTPUT = Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
RESERVE_BYTES = 10_000_000_000  # decimal GB, not GiB
GROWTH_BYTES = dict(zip(native.STAGES, [n * native.GIB for n in (1, 1, 2, 2, 8, 12, 2, 2)]))
EXCLUDED = {0, 501}


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def save(path, data):
    tmp = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    with tmp.open('w') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def select(manifest):
    samples = manifest['identity']['samples']
    ids = [s['index'] for s in samples]
    if (manifest['identity']['layout'] != 'GEN-OUTPUT-001/v1' or len(ids) != 70
            or len(set(ids)) != 70 or not EXCLUDED.issubset(ids)):
        raise RuntimeError('Expected exact original70 keyset including completed0/501')
    if any(s['variant'] != 'photorealistic' or s['seed'] != 16806 for s in samples):
        raise RuntimeError('Unexpected variant/seed')
    remaining = sorted(set(ids) - EXCLUDED)
    if len(remaining) != 68 or set(remaining) & EXCLUDED or set(remaining) | EXCLUDED != set(ids):
        raise RuntimeError('Remaining68 partition mismatch')
    return remaining


def build_plan(method, output=OUTPUT):
    if output.resolve() == native.OUTPUT.resolve():
        raise RuntimeError('Never mix batch into immutable pilot root')
    manifest = json.loads((method / 'manifest.json').read_text())
    indices = select(manifest)
    scenes = []
    for index in indices:
        identity, digest, source, scene, rows = native.plan(method, index, output=output)
        scenes.append(dict(index=index, identity=identity, native_identity=digest,
                           source=str(source), scene=str(scene), commands=rows))
    return dict(schema='native-batch/v1', method=str(method.resolve()), output=str(output.resolve()),
                excluded=sorted(EXCLUDED), indices=indices, scenes=scenes,
                batch_runner_sha256=native.sha(__file__), reserve_bytes=RESERVE_BYTES,
                growth_bytes=GROWTH_BYTES, monitor_seconds=15,
                order='scene-major-original-index', no_delete=True)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


class SpacePause(Exception):
    def __init__(self, budget):
        super().__init__('Space admission paused; preserve all files')
        self.budget = budget


def admission(scene, stage, copy_bytes, plan):
    free = shutil.disk_usage(scene).free
    budget = dict(free_bytes=free, copy_bytes=copy_bytes,
                  growth_bytes=plan['growth_bytes'][stage], reserve_bytes=plan['reserve_bytes'], utc=utc())
    if free < copy_bytes + budget['growth_bytes'] + budget['reserve_bytes']:
        raise SpacePause(budget)
    return budget


def code_check(plan):
    first = plan['scenes'][0]['identity']
    if native.sha(__file__) != plan['batch_runner_sha256'] or native.sha(native.__file__) != first['runner_sha256']:
        raise RuntimeError('Runner changed during immutable batch')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=native.REPO, text=True).strip()
    diff = subprocess.check_output(['git', 'diff', 'HEAD', '--binary'], cwd=native.REPO)
    if head != first['repo_head'] or hashlib.sha256(diff).hexdigest() != first['diff_sha256']:
        raise RuntimeError('Repository changed during immutable batch')


def run_model(attempt, cmd, plan, budget):
    start, mono = utc(), time.monotonic()
    initial = native.payload_bytes(attempt / 'payload')
    warning = False
    with (attempt / 'gpu.csv').open('w') as metrics, (attempt / 'stdout.log').open('w') as log, (attempt / 'disk.jsonl').open('a') as disk:
        monitor = subprocess.Popen(['nvidia-smi', '--query-gpu=timestamp,memory.used,utilization.gpu',
                                    '--format=csv', '--loop-ms=1000'], stdout=metrics, stderr=subprocess.STDOUT)
        try:
            env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
            timer = str(Path(os.environ['LAYERPANO_NATIVE_PREFIX']) / 'bin/time')
            save(attempt / 'launch-intent.json', dict(argv=cmd, started_utc=start, identity=digest(plan)))
            child = subprocess.Popen([timer, '-v', '-o', str(attempt / 'time.txt')] + cmd,
                                     cwd=native.REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
            save(attempt / 'job.json', dict(pid=child.pid, argv=cmd, cwd=str(native.REPO),
                                          started_utc=start, started_monotonic=mono))
            while True:
                retained = native.payload_bytes(attempt / 'payload')
                free = shutil.disk_usage(attempt).free
                growth = max(0, retained - initial)
                exceeded = growth > budget['growth_bytes'] or free < plan['reserve_bytes']
                warning = warning or exceeded
                row = dict(utc=utc(), monotonic=time.monotonic(), free_bytes=free,
                           payload_bytes=retained, growth_bytes=growth, warning=exceeded)
                disk.write(json.dumps(row) + '\n'); disk.flush()
                if exceeded:
                    save(attempt / 'warning.json', row)
                try:
                    code = child.wait(timeout=plan['monitor_seconds'])
                    break
                except subprocess.TimeoutExpired:
                    pass
        finally:
            monitor.terminate(); monitor.wait()
    final = native.payload_bytes(attempt / 'payload')
    free = shutil.disk_usage(attempt).free
    warning = warning or max(0, final - initial) > budget['growth_bytes'] or free < plan['reserve_bytes']
    result = dict(exit=code, started_utc=start, ended_utc=utc(),
                  started_monotonic=mono, ended_monotonic=time.monotonic(),
                  wall_seconds=time.monotonic() - mono, payload_bytes=final,
                  growth_bytes=final - initial, free_bytes=free, warning=warning)
    save(attempt / 'exit.json', result)
    if code:
        raise RuntimeError(f'Model exit{code}; retained partial {attempt}')
    return result


def run_stage(scene, row, stage_index, previous, plan, identity):
    stage = native.STAGES[stage_index]
    dest = scene / f'stage_{stage_index + 2}_{stage}'
    if dest.exists():
        receipt = json.loads((dest / 'receipt.json').read_text())
        if receipt['identity'] != identity or receipt['stage'] != stage or receipt['exit'] != 0:
            raise RuntimeError('Completed receipt identity/stage/exit mismatch')
        native.verify(dest / 'payload', receipt['files'])
        return dest / 'payload', False
    partials = list(scene.glob(f'.stage_{stage_index + 2}_{stage}.partial-*'))
    if len(partials) > 1:
        raise RuntimeError('Multiple retained partials require explicit inspection')
    if partials:
        attempt = partials[0]
        prep = json.loads((attempt / 'prepared.json').read_text()) if (attempt / 'prepared.json').exists() else {}
        if (attempt / 'job.json').exists() or (attempt / 'launch-intent.json').exists() or prep.get('identity') != identity:
            raise RuntimeError(f'Unfinished model/copy partial; never overwrite/replay: {attempt}')
        native.verify(attempt / 'payload', prep['files'])
    else:
        budget = admission(scene, stage, native.payload_bytes(previous), plan)
        attempt = scene / f'.stage_{stage_index + 2}_{stage}.partial-{uuid.uuid4().hex}'
        attempt.mkdir()
        save(attempt / 'space-precopy.json', budget)
        payload = attempt / 'payload'
        if previous:
            shutil.copytree(previous, payload)
        else:
            payload.mkdir()
        save(attempt / 'prepared.json', dict(identity=identity, files=native.inventory(payload)))
    budget = admission(scene, stage, 0, plan)
    save(attempt / 'space-prelaunch.json', budget)
    cmd = native.commands(attempt / 'payload', Path(row['source']), row['identity']['sample']['scene_type'])[stage_index]
    result = run_model(attempt, cmd, plan, budget)
    native.validate(stage, attempt / 'payload')
    files = native.inventory(attempt / 'payload')
    save(attempt / 'receipt.json', dict(identity=identity, stage=stage, files=files, **result))
    if dest.exists():
        raise RuntimeError('Destination appeared; preserving partial instead of replacing')
    attempt.rename(dest)
    return dest / 'payload', result['warning']


def execute(plan, identity, check=code_check):
    root = Path(plan['output'])
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.batch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stored = root / 'plan.json'
        if stored.exists() and json.loads(stored.read_text()) != plan:
            raise RuntimeError('Immutable plan changed; no overwrite')
        if not stored.exists():
            save(stored, plan)
        completed = []
        state = dict(identity=identity, pid=os.getpid(), started_utc=utc(), status='running', completed=completed)
        save(root / 'state.json', state)
        try:
            for row in plan['scenes']:
                scene = Path(row['scene']); scene.mkdir(parents=True, exist_ok=True)
                previous = None
                for i, stage in enumerate(native.STAGES):
                    state.update(index=row['index'], stage=stage, updated_utc=utc())
                    save(root / 'state.json', state)
                    check(plan)
                    if native.sha(row['source']) != row['identity']['source_sha256']:
                        raise RuntimeError('Source PNG changed')
                    previous, warning = run_stage(scene, row, i, previous, plan, identity)
                    save(scene / 'retained.json', dict(bytes=native.payload_bytes(scene), utc=utc()))
                    if warning:
                        state.update(status='paused', reason='growth-warning', safe_boundary=True)
                        save(root / 'state.json', state)
                        save(root / 'pause.json', state)
                        return 75
                completed.append(row['index'])
                save(scene / 'complete.json', dict(index=row['index'], identity=identity, utc=utc(),
                                                  retained_bytes=native.payload_bytes(scene)))
                save(root / 'state.json', state)
            state.update(status='completed', ended_utc=utc())
            code = 0
        except SpacePause as e:
            state.update(status='paused', reason='space', budget=e.budget, safe_boundary=True, ended_utc=utc())
            save(root / 'pause.json', state)
            code = 75
        except Exception as e:
            state.update(status='failed', error=str(e), ended_utc=utc())
            save(root / 'state.json', state)
            raise
        save(root / 'state.json', state)
        return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-method-root', type=Path, required=True)
    parser.add_argument('--output-root', type=Path, default=OUTPUT)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--approved-plan')
    args = parser.parse_args()
    plan = build_plan(args.input_method_root, args.output_root)
    identity = digest(plan)
    print(json.dumps(dict(plan=plan, approval_identity=identity)), flush=True)
    if not args.execute:
        return 0
    if args.approved_plan != identity:
        raise RuntimeError('Exact approved batch plan required')
    if os.environ.get('HF_HOME') != '/workspace/layerpano3d-a6000/hf':
        raise RuntimeError('Source env.sh first')
    if subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True).strip():
        raise RuntimeError('GPU already busy; do not replay')
    return execute(plan, identity)


if __name__ == '__main__':
    sys.exit(main())
