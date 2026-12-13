"""Read-only NAS-backed completed-scene verification/export; never deletes or fetches.

Explicit trusted read-only mounts and manifest-pinned remote hash readers are
supported. Remote mode exports URI/size/SHA only, never a pretend local Path.
No credential discovery or local fallback for a scene declared offloaded.
Original receipts/artifacts remain unchanged.
"""
import json
from pathlib import Path
from urllib.parse import urlsplit, unquote
import compact_storage as c

SCHEMA = 'nas-offload/v1'
RECORD = '.storage/offload.json'


def manifest_digest(entries):
    import hashlib
    return hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def regular(root, relative):
    root = Path(root).absolute()
    for p in [root, *root.parents]:
        if p.is_symlink():
            raise RuntimeError('Symlink mount ancestor')
    return c.safe(root, relative)


def mounted(uri, mounts):
    """Map an exact URI namespace to an explicitly supplied mounted root."""
    u = urlsplit(uri)
    if u.scheme != 'ssh' or not u.hostname or u.username or u.port or u.query or u.fragment:
        raise RuntimeError('Unsupported NAS URI')
    # No encoded separators/traversal or namespace-prefix ambiguity.
    if unquote(uri) != uri:
        raise RuntimeError('Encoded NAS URI')
    matches = [(prefix, root) for prefix, root in mounts.items()
               if uri.startswith(prefix.rstrip('/') + '/')]
    if len(matches) != 1:
        raise RuntimeError('NAS mount unavailable or ambiguous')
    prefix, root = matches[0]
    root = Path(root)
    if not root.is_absolute() or not root.is_dir():
        raise RuntimeError('NAS mount unavailable')
    return regular(root, uri[len(prefix.rstrip('/')) + 1:])


def checked(path, size, sha256):
    if c.stable(path, sha256)['size'] != size:
        raise RuntimeError('Offload size mismatch')
    return path


def build_record(scene, entries, acceptance, namespace):
    """Prepare a sidecar proposal only. Caller persists exact manifest separately.

    No production mutation, deletion, or payload rehash occurs here. Binding to an
    acceptance record is provenance, not independent proof of remote durability;
    verify_completed performs the actual readback before any skip/export.
    """
    scene = Path(scene).absolute()
    complete = json.loads(regular(scene, 'complete.json').read_text())
    digest = manifest_digest(entries)
    if (acceptance.get('status') != 'verified' or acceptance.get('manifest_sha256') != digest
            or acceptance.get('index') != complete['index']
            or acceptance.get('files') != len(entries)
            or acceptance.get('bytes') != sum(e['bytes'] for e in entries)
            or acceptance.get('source_verified') is not True
            or acceptance.get('independent_destination_readback') is not True):
        raise RuntimeError('Unverified or mismatched backup acceptance')
    by_source, destinations = {}, set()
    for e in entries:
        src = Path(e['source'])
        if not src.is_absolute() or not src.is_relative_to(scene):
            raise RuntimeError('Manifest source outside scene')
        rel = str(src.relative_to(scene))
        regular(scene, rel)
        # Validate destination lexical safety, without probing the local NAS.
        c.safe(Path('/unmounted-nas'), e['destination_relative'])
        if rel in by_source or e['destination_relative'] in destinations:
            raise RuntimeError('Duplicate backup path')
        if type(e['bytes']) is not int or e['bytes'] < 0:
            raise RuntimeError('Invalid size')
        if len(e['sha256']) != 64 or any(x not in '0123456789abcdef' for x in e['sha256']):
            raise RuntimeError('Invalid SHA')
        by_source[rel] = e
        destinations.add(e['destination_relative'])
    controls = {rel: dict(size=e['bytes'], sha256=e['sha256'])
                for rel, e in by_source.items() if 'payload' not in Path(rel).parts}
    if 'complete.json' not in controls:
        raise RuntimeError('Completion not backed up')
    return dict(schema=SCHEMA, scene=str(scene), index=complete['index'],
                identity=complete['identity'], manifest='offload-manifest.json',
                manifest_sha256=digest, acceptance=acceptance, namespace=namespace.rstrip('/'),
                controls=controls, policy='completed-scene-only; no regeneration; preserve controls')


def load_record(scene):
    scene = Path(scene).absolute()
    record = json.loads(regular(scene, RECORD).read_text())
    if record.get('schema') != SCHEMA or record.get('scene') != str(scene):
        raise RuntimeError('Offload scene/schema mismatch')
    manifest = regular(scene / '.storage', record['manifest'])
    entries = json.loads(manifest.read_text())
    # Reconstruct all bindings, including acceptance/controls, rather than trusting
    # mutable fields inside the sidecar or a changed backup manifest.
    rebuilt = build_record(scene, entries, record['acceptance'], record['namespace'])
    if record != rebuilt:
        raise RuntimeError('Offload binding changed')
    return record, entries


def require_local(info):
    """Local-byte consumers must not turn an SSH URI into a filesystem path."""
    if 'path' not in info:
        raise RuntimeError('Remote-only artifact: local-byte consumer unsupported')
    return Path(info['path'])


def verify_completed(scene, row, plan, identity, stages, mounts, remote_config=None):
    """Return an export mapping only after all local controls + NAS hashes pass.

    Missing/corrupt/unreachable data is an error, never a request to regenerate.
    An offload declaration on an incomplete scene is always rejected.
    """
    record, entries = load_record(scene)
    return _verify_completed(scene,row,plan,identity,stages,mounts,remote_config,record,entries)


def preflight_proposal(scene,row,plan,identity,stages,record,entries,config,snapshot,capacity_archive=None):
    """Read-only predeployment proof; no sidecar/snapshot writes or launch.

    Uses the production verifier, but explicit in-memory boundary metadata. This
    does NOT replace the installed sidecar verification required at real launch.
    """
    if config.get('transport') != 'boundary-snapshot':
        raise RuntimeError('Proposal requires explicit boundary snapshot')
    return _verify_completed(scene,row,plan,identity,stages,{},config,record,entries,snapshot,capacity_archive)


def _verify_completed(scene,row,plan,identity,stages,mounts,remote_config,record,entries,snapshot=None,capacity_archive=None):
    scene = Path(scene).absolute()
    if record != build_record(scene,entries,record['acceptance'],record['namespace']):
        raise RuntimeError('Offload proposal binding changed')
    if plan.get('offload_manifests', {}).get(str(row['index'])) != record['manifest_sha256']:
        raise RuntimeError('Offload manifest not pinned by versioned plan')
    allowed = {identity, plan['parent_identity']}
    # A new versioned plan has a new digest; explicitly pin its predecessor,
    # rather than rewriting historical completion/receipt identities.
    if 'resume_identity' in plan:
        allowed.add(plan['resume_identity'])
    if plan.get('capacity_continuation'):
        import capacity_continuation
        allowed = (capacity_continuation.allowed_identities(plan,identity) if capacity_archive is None
                   else capacity_continuation.lineage(plan,identity,capacity_archive))
    if record['index'] != row['index'] or record['identity'] not in allowed:
        raise RuntimeError('Completed scene identity mismatch')
    if list(scene.glob('.stage_*.partial-*')):
        raise RuntimeError('Completed scene retains partial; manual diagnosis required')
    for rel, info in record['controls'].items():
        checked(regular(scene, rel), info['size'], info['sha256'])
    backed = {str(Path(e['source']).relative_to(scene)): e for e in entries}
    remote = {}
    if remote_config is not None:
        import offload_remote
        if mounts or remote_config.get('namespace') != record['namespace']:
            raise RuntimeError('Explicit unambiguous remote namespace required')
        # URI validation remains independent from transport configuration.
        u = urlsplit(record['namespace'])
        if (u.scheme != 'ssh' or not u.hostname or u.username or u.port or u.query
                or u.fragment or unquote(record['namespace']) != record['namespace']
                or '..' in Path(u.path).parts):
            raise RuntimeError('Unsupported remote namespace')
        if snapshot is None:
            offload_remote.verify(remote_config, record['manifest_sha256'], entries, record['acceptance'])
        else:
            import offload_boundary
            pin=record['manifest_sha256']
            offload_boundary.validate(snapshot,remote_config,identity,remote_config['manifest_pins'])
            expected=dict(protocol=offload_remote.PROTOCOL,manifest_sha256=pin,acceptance=record['acceptance'],
                          entries=[dict(destination_relative=e['destination_relative'],bytes=e['bytes'],sha256=e['sha256']) for e in entries])
            if snapshot['responses'][pin] != expected:
                raise RuntimeError('Proposal snapshot response mismatch')
    for canonical, entry in backed.items():
        uri = record['namespace'] + '/' + entry['destination_relative']
        remote[canonical] = (uri, None if remote_config is not None else
            checked(mounted(uri, mounts), entry['bytes'], entry['sha256']))
    export = {}
    for i, name in enumerate(stages):
        stage = scene / f'stage_{i+2}_{name}'
        receipt_rel = str(stage.relative_to(scene) / 'receipt.json')
        if receipt_rel not in record['controls']:
            raise RuntimeError('Missing backed-up stage receipt')
        receipt = json.loads(regular(scene, receipt_rel).read_text())
        if receipt['exit'] != 0 or receipt['identity'] not in allowed:
            raise RuntimeError('Stage receipt identity mismatch')
        artifacts_rel = str(stage.relative_to(scene) / 'artifacts.json')
        if (stage/'artifacts.json').exists() and artifacts_rel not in record['controls']:
            raise RuntimeError('Unbound stage artifacts')
        for logical, info in c.logical(stage).items():
            canonical = info['canonical']
            regular(scene, canonical)
            if canonical not in backed or backed[canonical]['sha256'] != info['sha256']:
                raise RuntimeError('Unbacked canonical artifact')
            e = backed[canonical]
            uri, path = remote[canonical]
            export[f'{stage.name}/{logical}'] = dict(uri=uri,
                size=e['bytes'], sha256=e['sha256'], original_canonical=canonical,
                manifest_sha256=record['manifest_sha256'])
            if remote_config is not None and remote_config.get('transport') == 'boundary-snapshot':
                export[f'{stage.name}/{logical}']['verification_semantics'] = 'controller-preverified boundary snapshot; not live NAS access'
            if path is not None:
                export[f'{stage.name}/{logical}']['path'] = str(path)
    return export


def main():
    import argparse
    import native_batch as b
    import native_pilot as n
    parser = argparse.ArgumentParser(description='Read-only verified NAS artifact export (no fetch or deletion)')
    parser.add_argument('plan', type=Path)
    parser.add_argument('index', type=int)
    transport = parser.add_mutually_exclusive_group(required=True)
    transport.add_argument('--mounts', type=Path,
                           help='Explicit trusted read-only URI-prefix to mounted-root JSON mapping')
    transport.add_argument('--remote', type=Path, help='Explicit manifest-pinned read-only protocol config')
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    rows = [row for row in plan['scenes'] if row['index'] == args.index]
    if len(rows) != 1:
        raise RuntimeError('Exact scene required')
    row = rows[0]
    if c.sha(row['source']) != row['identity']['source_sha256']:
        raise RuntimeError('Source changed')
    remote_config = json.loads(args.remote.read_text()) if args.remote else None
    if remote_config is not None and remote_config.get('transport') == 'boundary-snapshot':
        remote_config = dict(remote_config, plan_identity=b.digest(plan),
                             manifest_pins=list(plan['offload_manifests'].values()))
    export = verify_completed(row['scene'], row, plan, b.digest(plan), n.STAGES,
                              json.loads(args.mounts.read_text()) if args.mounts else {},
                              remote_config)
    print(json.dumps(export, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
