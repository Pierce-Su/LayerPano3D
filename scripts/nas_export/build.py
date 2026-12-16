"""Build an immutable, NAS-relative export from preserved resolver evidence.

No generation, source mutation, deletion, or stage snapshot copying. Original
control bytes are historical evidence; portable.json is the recovery authority.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

PIN = 'ab870a799777e882093713b612c22f1a7f373c8ed3e1a2643e7a378a55d1570d'
PROV = '_provenance/local-preservation-65255216/v1-t_b3d7913d'
STAGES = {'panodepth': 'stage_2_panodepth', 'autolayering': 'stage_3_autolayering',
          'layerdata': 'stage_4_layerdata', 'sr': 'stage_5_sr',
          'traindata': 'stage_6_traindata', 'gs': 'stage_7_gs',
          'render360': 'stage_8_render360', 'renderzigzag': 'stage_9_renderzigzag'}

def digest(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(p):
    return json.loads(Path(p).read_text())

def safe_rel(s):
    p = PurePosixPath(s)
    if p.is_absolute() or '..' in p.parts or not p.parts:
        raise ValueError(s)
    return str(p)

def scene_rel(source, index):
    marker = '/index_' + index + '/'
    assert marker in source, source
    return source.split(marker, 1)[1]

def rescue_rel(source):
    base = 'io-corrected-run/'
    if base not in source:
        if '/stage_1_t2p/' in source: return 'stage_1_t2p/rgb.png'
        if source.endswith('/depth.npy'): return 'stage_2_panodepth/payload/layering/depth.npy'
        if source.endswith('/depth_pred.png'): return 'stage_3_autolayering/payload/layering/depth_pred.png'
        return None
    rel = source.split(base, 1)[1]
    if rel.startswith('logs/'):
        _, stage, name = rel.split('/', 2)
        return STAGES[stage] + '/' + name
    if not rel.startswith('data/'): return None
    rel = rel[5:]
    name = PurePosixPath(rel).name
    if rel.startswith('traindata/'): stage = 'traindata'
    elif rel.startswith('layering/'):
        if name.endswith('_sr.png') or name == 'rgb_sr.png': stage = 'sr'
        elif 'inpaint' in name or 'lama' in name: stage = 'layerdata'
        else: stage = 'autolayering'
    elif name.endswith('_zigzag.mp4') or name == 'camera_zigzag.json': stage = 'renderzigzag'
    elif name.endswith('_0deg.mp4') or name == 'camera_360.json': stage = 'render360'
    else: stage = 'gs'
    return STAGES[stage] + '/payload/' + rel

def build(root, output):
    root, output = Path(root), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    local = root/'local-preservation-65255216'
    pre = root/'pre-destroy-65255216'
    assert digest(local/'source-manifest-v2.json') == PIN
    records, groups, logical, parents = [], [], [], []
    # Existing historical content may be referenced, but only selected dependencies
    # are freshly hashed by the receiver; the other 60 scenes are not rescanned.
    historical = read(pre/'source-to-nas.json')
    (output/'historical-shape.txt').write_text(str(historical)[:1800])
    def add(e, preferred, group, kind='source'):
        e = dict(e)
        assert re.fullmatch('[a-f0-9]{64}', e['sha256'])
        src = e['source']
        assert src.startswith('/workspace/') and '..' not in PurePosixPath(src).parts
        records.append(dict(source_uri=e.get('source_uri', 'vast://65255216'+src),
                            source=src, local=e['local'], bytes=e['bytes'], sha256=e['sha256'],
                            preferred=safe_rel(preferred), group=group, kind=kind))
    paths = sorted(local.glob('native-*-resolver.json')) + sorted(local.glob('pilot-*-resolver.json')) + [local/'manual-assisted-0568-resolver.json']
    assert len(paths) == 10
    for path in paths:
        d = read(path); group = path.name.removesuffix('-resolver.json'); index = group.split('-')[-1]
        assisted = group.startswith('manual')
        base = ('_variants/manual-assisted-rescue-0568/' if assisted else '')+'photorealistic/index_'+index
        groups.append(dict(name=group, index=index, scene=base, classification='manual-assisted' if assisted else 'native'))
        parents.append(dict(name=path.name, sha256=digest(path)))
        src_to_record = {}
        for e in d['files']:
            if assisted: rel = rescue_rel(e['source'])
            else: rel = scene_rel(e['source'], index)
            # Keep original absolute references intact only as historical evidence.
            historical_control = rel and (PurePosixPath(rel).name in ('artifacts.json','storage-index.json') or rel.startswith('.storage/'))
            preferred = base+'/'+rel if rel and not historical_control else PROV+'/originals/'+e['source'].lstrip('/')
            add(e, preferred, group)
            src_to_record[e['source']] = records[-1]
        if d['logical']:
            for a in d['logical']:
                logical.append(dict(group=group, stage=PurePosixPath(a['control']).parent.name,
                                    logical=a['logical'], sha256=a['reference']['sha256'],
                                    bytes=a['reference']['size']))
        elif not assisted:
            for e in d['files']:
                if e['source'].endswith('/receipt.json'):
                    receipt = read(e['local']); assert receipt['exit'] == 0
                    stage = PurePosixPath(e['source']).parent.name
                    for name, sha in receipt['files'].items():
                        source = str(PurePosixPath(e['source']).parent/'payload'/name)
                        f = src_to_record[source]; assert f['sha256'] == sha
                        logical.append(dict(group=group, stage=stage, logical=name, sha256=sha, bytes=f['bytes']))
        else:
            for r in records:
                if r['group'] == group and '/payload/' in r['preferred']:
                    stage, name = r['preferred'].split('/index_0568/')[1].split('/payload/')
                    logical.append(dict(group=group, stage=stage, logical=name, sha256=r['sha256'], bytes=r['bytes']))
        for s in d['symlinks']:
            assert s['target'] in src_to_record, s
            target = src_to_record[s['target']]
            logical.append(dict(group=group, stage='original-symlink', logical=s['path'],
                                sha256=target['sha256'], bytes=target['bytes']))
    for name in ['additional-resolver.json', 'scene-control-resolver.json']:
        path = pre/name; parents.append(dict(name=name, sha256=digest(path)))
        for e in read(path)['files']:
            assert not e.get('secret_pattern_flags'), e['source']
            add(e, PROV+'/originals/'+e['source'].lstrip('/'), 'provenance')
    # Include audit receipts, exact source copies and the published user-fork bare
    # repository. No model/env/SSH directory traversal or credentials are included.
    for folder, names in [(pre, None), (local, None)]:
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.suffix in ('.json','.md','.txt','.log','.stderr'):
                data = dict(source='/workspace/local-preservation-evidence/'+folder.name+'/'+p.name,
                            local=str(p), source_uri=p.as_uri(), bytes=p.stat().st_size, sha256=digest(p))
                add(data, PROV+'/evidence/'+folder.name+'/'+p.name, 'provenance', 'evidence')
    for sub in ['published.git','source-copies','audit-scripts']:
        for p in sorted((pre/sub).rglob('*')):
            if p.is_file():
                assert not p.is_symlink()
                e = dict(source='/workspace/local-preservation-evidence/'+sub+'/'+str(p.relative_to(pre/sub)),
                         local=str(p), source_uri=p.as_uri(), bytes=p.stat().st_size, sha256=digest(p))
                add(e, PROV+'/'+sub+'/'+str(p.relative_to(pre/sub)), 'provenance', 'evidence')
    inputs = read(pre/'generation-input-local-check.json')
    for row in inputs['records']:
        if row['path'].endswith('/stage_1_t2p/rgb.png'):
            continue  # ten relevant input PNGs are already resolver-bound above
        e = dict(source=inputs['source_root']+'/'+row['path'], local=inputs['local_root']+'/'+row['path'],
                 bytes=row['bytes'],sha256=row['sha256'])
        add(e,PROV+'/input-controls/'+row['path'],'provenance','input-metadata')
    # Freeze source signatures and fully verify every distinct local source path.
    checked = {}
    for r in records:
        p = Path(r['local'])
        if str(p) not in checked:
            a = p.stat(); h = digest(p); b = p.stat()
            sig = lambda s: [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
            assert sig(a) == sig(b), str(p)
            checked[str(p)] = dict(signature=sig(b), sha256=h)
        c = checked[str(p)]
        assert c['signature'][2] == r['bytes'] and c['sha256'] == r['sha256'], str(p)
    # One physical file per content hash across the newly required export. Every
    # source and logical alias maps explicitly to that NAS-relative owned file.
    physical, hash_to_dest, seen_source = [], {}, {}
    group_order = {g['name']: i for i,g in enumerate(groups)}
    records.sort(key=lambda r: (group_order.get(r['group'],100), r['preferred'].startswith(PROV), r['preferred']))
    for r in records:
        h = r['sha256']
        if h not in hash_to_dest:
            dest = r['preferred']
            assert dest not in {x['destination'] for x in physical}, dest
            hash_to_dest[h] = dest
            physical.append(dict(local=r['local'], destination=dest, bytes=r['bytes'], sha256=h, group=r['group']))
        r['nas_relative'] = hash_to_dest[h]
        key = r['source_uri']
        if key in seen_source: assert seen_source[key] == h, key
        seen_source[key] = h
    for a in logical:
        a['nas_relative'] = hash_to_dest[a['sha256']]
    import os
    for group in groups:
        stages = sorted({a['stage'] for a in logical if a['group'] == group['name'] and a['stage'] != 'original-symlink'})
        for stage in stages:
            aliases = [a for a in logical if a['group'] == group['name'] and a['stage'] == stage]
            files = {a['logical']: dict(canonical=os.path.relpath(a['nas_relative'],group['scene']),
                       uri=os.path.relpath(a['nas_relative'],group['scene']),size=a['bytes'],sha256=a['sha256']) for a in aliases}
            generated = output/(group['name']+'-'+stage+'-artifacts.json')
            generated.write_text(json.dumps(dict(schema='stage-references/v1',files=files,
                provenance=os.path.relpath(PROV+'/portable.json',group['scene']),
                note='Portable references; original control bytes retained in provenance'),sort_keys=True,indent=2)+'\n')
            physical.append(dict(local=str(generated),destination=group['scene']+'/'+stage+'/artifacts.json',
                bytes=generated.stat().st_size,sha256=digest(generated),group=group['name']))
    portable = dict(schema='portable-nas-export/v1', method='LayerPano3D', provenance=PROV,
                    parent_manifest_sha256=PIN, parents=parents, groups=groups,
                    originals=[{k:v for k,v in r.items() if k not in ('local','preferred')} for r in records], logical=logical,
                    interpretation='Original controls are immutable historical evidence. nas_relative is relative to method root; no original URI is a recovery dependency.',
                    native_0568='method_failed; assisted result is separate and not native success')
    (output/'portable.json').write_text(json.dumps(portable,sort_keys=True,indent=2)+'\n')
    mapping = output/'portable.json'
    physical.append(dict(local=str(mapping),destination=PROV+'/portable.json',bytes=mapping.stat().st_size,sha256=digest(mapping),group='provenance'))
    candidate_hashes = {r['sha256'] for r in records}
    candidates = [e for e in historical if e['sha256'] in candidate_hashes and '/payload/' not in e['destination_relative']]
    plan = dict(schema='nas-export-plan/v1',provenance=PROV, parent_manifest_sha256=PIN,groups=groups,
                historical_candidates=candidates,
                files=physical,source_signatures=checked, portable_sha256=digest(mapping))
    (output/'plan.json').write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
    print(json.dumps(dict(groups=len(groups),physical=len(physical),bytes=sum(x['bytes'] for x in physical),original_refs=len(records),logical_aliases=len(logical),source_paths=len(checked),plan_sha256=digest(output/'plan.json'))))

if __name__ == '__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('root'); ap.add_argument('output'); a=ap.parse_args(); build(a.root,a.output)
