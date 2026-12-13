"""Versioned same-scene byte-equivalence migration. Never deletes unique bytes.
Legacy receipts remain immutable historical inventories, not physical-path claims.
Only files inside completed stage payloads can be removed; no partials/logs touched.
"""
import hashlib
import json
import os
from pathlib import Path
import uuid


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def stable(p, expected=None):
    if p.is_symlink() or not p.is_file():
        raise RuntimeError('Not a regular owned file: ' + str(p))
    a = p.stat()
    digest = sha(p)
    b = p.stat()
    if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) != (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns):
        raise RuntimeError('File changed while hashing: ' + str(p))
    if expected is not None and digest != expected:
        raise RuntimeError('SHA mismatch: ' + str(p))
    return dict(size=b.st_size, sha256=digest)


def safe(root, rel):
    p = Path(rel)
    if p.is_absolute() or '..' in p.parts or not p.parts:
        raise RuntimeError('Unsafe relative path')
    out = root / p
    for parent in [root, *out.relative_to(root).parents]:
        candidate = parent if parent == root else root / parent
        if candidate.is_symlink():
            raise RuntimeError('Symlink ancestor')
    if out.is_symlink():
        raise RuntimeError('Symlink file')
    return out


def save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + '.tmp-' + uuid.uuid4().hex)
    with tmp.open('x') as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def logical(stage):
    artifacts = stage / 'artifacts.json'
    if artifacts.exists():
        data=json.loads(artifacts.read_text())
        receipt=json.loads((stage/'receipt.json').read_text())
        if data['legacy_receipt_sha256']!=sha(stage/'receipt.json') or {k:v['sha256'] for k,v in data['files'].items()}!=receipt['files']:
            raise RuntimeError('Stage reference/receipt mismatch')
        return data['files']
    receipt = json.loads((stage / 'receipt.json').read_text())
    return {rel: dict(canonical=str(Path(stage.name)/'payload'/rel), sha256=h)
            for rel,h in receipt['files'].items()}


def plan(scene, preserved_extras=()):
    scene = scene.absolute()
    if not preserved_extras and (scene/'storage-index.json').exists():
        prior=json.loads((scene/'storage-index.json').read_text())
        saved=json.loads(safe(scene,prior['migration']).read_text())
        preserved_extras=[e['path'] for e in saved.get('preserved_extras',[])]
    extras={rel:stable(safe(scene,rel)) for rel in preserved_extras}
    if scene.is_symlink():
        raise RuntimeError('Scene symlink')
    stages = sorted((p for p in scene.glob('stage_*') if (p/'receipt.json').is_file()),
                    key=lambda p:int(p.name.split('_')[1]))
    if not stages:
        raise RuntimeError('No completed stages')
    seen, entries, receipts = {}, [], {}
    for stage in stages:
        receipt = json.loads((stage/'receipt.json').read_text())
        if receipt['exit'] != 0:
            raise RuntimeError('Non-success receipt')
        receipts[stage.name] = sha(stage/'receipt.json')
        current = logical(stage)
        if set(current) != set(receipt['files']):
            raise RuntimeError('Logical inventory mismatch')
        physical = {str(p.relative_to(stage/'payload')) for p in (stage/'payload').rglob('*') if p.is_file() or p.is_symlink()}
        allowed={str(Path(rel).relative_to(Path(stage.name)/'payload')) for rel in extras
                 if Path(rel).is_relative_to(Path(stage.name)/'payload')}
        if not physical.issubset(set(current)|allowed):
            raise RuntimeError('Unreceipted payload file')
        for rel,h in sorted(receipt['files'].items()):
            actual = safe(scene,current[rel]['canonical'])
            info = stable(actual,h)
            own = str(Path(stage.name)/'payload'/rel)
            original = safe(scene,own)
            if original.exists():
                stable(original,h)
            key = (rel,h)
            canonical = seen.setdefault(key,current[rel]['canonical'])
            stable(safe(scene,canonical),h)
            entries.append(dict(stage=stage.name,logical=rel,old=own,canonical=canonical,
                                uri=safe(scene,canonical).as_uri(),**info))
    return dict(schema='compact-storage/v1',scene=str(scene),receipts=receipts,entries=entries,
                preserved_extras=[dict(path=rel,**info) for rel,info in extras.items()],
                policy='keep every unique native-path+SHA version; remove exact duplicates only')


def verify(scene, data):
    for e in data.get('preserved_extras',[]):
        if stable(safe(scene,e['path']),e['sha256'])['size']!=e['size']:
            raise RuntimeError('Preserved extra changed')
    for stage,h in data['receipts'].items():
        if sha(safe(scene,stage+'/receipt.json')) != h:
            raise RuntimeError('Legacy receipt changed')
    for e in data['entries']:
        info = stable(safe(scene,e['canonical']),e['sha256'])
        if info['size'] != e['size']:
            raise RuntimeError('Size mismatch')
    return True


def apply(scene, data):
    scene = Path(scene).absolute()
    if str(scene) != data['scene']:
        raise RuntimeError('Scene binding mismatch')
    verify(scene,data)  # all surviving bytes checked before first deletion
    ident = hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    record = scene/'.storage'/('migration-'+ident+'.json')
    if record.exists() and json.loads(record.read_text()) != data:
        raise RuntimeError('Migration collision')
    save(record,data)  # write-ahead old -> new equivalence, including original receipt hashes
    # Publish resolvable references before removing any old physical path. This
    # also makes an interrupted migration safely resumable from its write-ahead map.
    for stage in data['receipts']:
        files = {e['logical']:{k:e[k] for k in ('canonical','uri','size','sha256')}
                 for e in data['entries'] if e['stage']==stage}
        save(scene/stage/'artifacts.json',dict(schema='stage-references/v1',legacy_receipt_sha256=data['receipts'][stage],files=files))
    removed = 0
    for e in data['entries']:
        if e['old'] == e['canonical']:
            continue
        old = safe(scene,e['old'])
        if old.exists():
            stable(old,e['sha256'])
            stable(safe(scene,e['canonical']),e['sha256'])
            old.unlink()
            removed += e['size']
    verify(scene,data)
    save(scene/'storage-index.json',dict(schema=data['schema'],migration=str(record.relative_to(scene)),
         equivalence_sha256=sha(record),all_canonical_size_sha_verified=True,
         removed_duplicate_bytes_this_apply=removed,legacy_receipts_are_historical=True))
    return dict(removed_bytes=removed,logical_files=len(data['entries']),
                canonical_files=len({e['canonical'] for e in data['entries']}),migration=str(record))


def migrate(scene):
    scene = Path(scene)
    # Exclusive writer ownership is a required caller precondition.
    data = plan(scene)
    return apply(scene,data)
