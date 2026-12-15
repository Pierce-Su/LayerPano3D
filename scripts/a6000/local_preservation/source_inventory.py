"""Read-only, task-scoped source inventory. Runs on original Vast instance."""
import datetime
import hashlib
import json
import os
from pathlib import Path

BATCH = Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216/LayerPano3D/photorealistic')
PILOT = Path('/workspace/outputs/layerpano3d-vvt-resume-65255216/LayerPano3D/photorealistic')
RESCUE = Path('/workspace/outputs/rescue-sand-mountain-full-0568-t_118fbaaf/io-corrected-run')
SUPPORT = Path('/workspace/rescue-sand-mountain-full-0568-checkout-t_118fbaaf/scripts/rescue0568')


def fingerprint(p):
    s = p.stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)


def inventory(label, roots):
    paths = set()
    symlinks = []
    for root in roots:
        if not root.is_dir():
            raise RuntimeError('Missing root: ' + str(root))
        for parent, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if d not in ('__pycache__', '.git')]
            for name in files:
                p = Path(parent) / name
                if p.is_symlink():
                    target = p.resolve(strict=True)
                    if not str(target).startswith(('/workspace/inputs/', '/workspace/outputs/')) or not target.is_file():
                        raise RuntimeError('Unsupported symlink: ' + str(p))
                    symlinks.append({'path': str(p), 'target': str(target)})
                    paths.add(target)
                elif p.is_file():
                    paths.add(p)
    # Include exact existing input/output dependencies referenced by JSON controls.
    # Never walk an arbitrary directory, model cache, environment, or other campaign.
    inspected = set()
    while True:
        todo = [p for p in paths - inspected if p.suffix == '.json']
        if not todo:
            break
        for p in todo:
            inspected.add(p)
            try:
                data = json.loads(p.read_text())
            except (ValueError, UnicodeError):
                continue
            for value in strings(data):
                value = value.removeprefix('file://')
                if value.startswith(('/workspace/inputs/', '/workspace/outputs/')):
                    dep = Path(value)
                    if dep.is_file() and not dep.is_symlink():
                        paths.add(dep)
    entries = []
    for p in sorted(paths):
        before = fingerprint(p)
        sha = digest(p)
        if before != fingerprint(p):
            raise RuntimeError('Source changed while hashing: ' + str(p))
        entries.append({'source': str(p), 'bytes': before[2], 'sha256': sha, 'stat': before})
    lookup = {e['source']: e for e in entries}
    hashlookup = {(e['sha256'], e['bytes']) for e in entries}
    logical = []
    gaps = []
    for p in sorted(paths):
        if p.name != 'artifacts.json':
            continue
        data = json.loads(p.read_text())
        for name, ref in data.get('files', {}).items():
            if not isinstance(ref, dict) or 'sha256' not in ref:
                continue
            uri = ref.get('uri', '')
            canonical = str(p.parent.parent / ref['canonical']) if ref.get('canonical') else uri.removeprefix('file://')
            key = (ref['sha256'], ref.get('size', ref.get('bytes')))
            item = {'control': str(p), 'logical': name, 'reference': ref, 'resolved_by_content': key in hashlookup}
            logical.append(item)
            if key not in hashlookup:
                gaps.append(item)
            elif canonical in lookup:
                if (lookup[canonical]['sha256'], lookup[canonical]['bytes']) != key:
                    raise RuntimeError('Canonical content mismatch: ' + canonical)
    return {'label': label, 'roots': list(map(str, roots)), 'entries': entries, 'logical': logical, 'gaps': gaps, 'symlinks': symlinks}


def main():
    selections = [('native-%04d' % n, [BATCH / ('index_%04d' % n)]) for n in (920, 922, 926, 930, 940, 950, 953)]
    selections += [('manual-assisted-0568', [RESCUE, SUPPORT])]
    selections += [('pilot-%04d' % n, [PILOT / ('index_%04d' % n)]) for n in (0, 501)]
    input_root = Path('/workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D/photorealistic')
    for label, roots in selections:
        n = 568 if label == 'manual-assisted-0568' else int(label.split('-')[-1])
        roots.append(input_root / ('index_%04d' % n) / 'stage_1_t2p')
    print(json.dumps({'schema': 'local-preservation/source-v1', 'instance': 65255216, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'scenes': [inventory(label, roots) for label, roots in selections]}, sort_keys=True))


if __name__ == '__main__':
    main()
