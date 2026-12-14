"""Explicit PM-authorized interpretation-only proof successor after run628 unlink.

Never hashes, deletes, renews proof, or launches. Parent proof is immutable and
must still be live. The controller must collect a new ALL-file stability receipt
for the derived envelope; original hash timestamps and identity remain visible.
"""
import json
from pathlib import Path
import compact_storage as c
import offload_remote as remote

SCHEMA = 'layerpano-3520-postdelete-derived/v1'
PARENT_ID = '5a03657e0a5d4b547144881098f0e949d67443c971185b5ac8d73deb6b103433'
PARENT_SHA = 'd955f98612ddf010e0d565f3e9196f4a80abe61d7a0e86a81e4d75e82296ffd5'
LEDGER_SHA = '33c8d11bff487df4a0da0791f2a4eb4c7576d5efc36953c8d0c3b78f0d1851ea'
CANDIDATE_SHA = 'c0a88563ed1cfc8ed2e0f3ad78cb1d022c1ad3a3a36012e69851b2809c226b1e'


def load(binding):
    if (binding.get('schema') != SCHEMA or binding.get('status') != 'ALREADY_EXECUTED'
            or binding.get('snapshot_sha256') != PARENT_SHA
            or binding.get('parent_identity') != PARENT_ID
            or binding.get('ledger_sha256') != LEDGER_SHA
            or binding.get('candidate_sha256') != CANDIDATE_SHA):
        raise RuntimeError('Unapproved derived proof lineage')
    def pinned(name, sha):
        path=Path(binding[name])
        path=remote.safe(str(path.parent),path.name)
        if c.sha(path)!=sha:
            raise RuntimeError('Derived parent evidence changed: '+name)
        return path
    parent=json.loads(pinned('snapshot',PARENT_SHA).read_text())
    ledger=pinned('ledger',LEDGER_SHA)
    candidate=json.loads(pinned('candidate',CANDIDATE_SHA).read_text())
    rows=[json.loads(line) for line in ledger.read_text().splitlines()]
    intents=[r['entry'] for r in rows if r['action']=='intent']
    deleted=[r['entry'] for r in rows if r['action']=='deleted']
    if (len(rows)!=14148 or len(candidate['files'])!=7074
            or sum(e['bytes'] for e in candidate['files'])!=124106941107
            or intents!=deleted or deleted!=candidate['files']
            or [r['action'] for r in rows]!=['intent','deleted']*7074
            or any(Path(e['source']).exists() or Path(e['source']).is_symlink() for e in deleted)):
        raise RuntimeError('Already-executed deletion ledger reconciliation failed')
    return parent


def validate(snapshot, config, now):
    import offload_boundary as boundary
    binding=config['parent_proof']
    if snapshot.get('proof_lineage')!=binding:
        raise RuntimeError('Derived proof binding mismatch')
    parent=load(binding)
    request=parent['request']
    boundary.validate(parent,request,PARENT_ID,request['manifests'],now)
    derived=snapshot['request']
    if (request['plan_identity']!=PARENT_ID
            or any(derived[k]!=request[k] for k in ('issued','expires','manifests','freshness_policy'))
            or derived['nonce']==request['nonce'] or derived['launch_id']==request['launch_id']
            or derived['plan_identity']==PARENT_ID):
        raise RuntimeError('Derived proof attempted renewal or old launch context')
    for key in set(parent)-{'request','stability'}:
        if snapshot.get(key)!=parent[key]:
            raise RuntimeError('Derived fullhash payload changed: '+key)
    if set(snapshot)!=set(parent)|{'proof_lineage'}:
        raise RuntimeError('Derived envelope fields changed')
    if snapshot['stability']['started']<parent['stability']['finished']:
        raise RuntimeError('Derived proof requires fresh final stability')
    return parent


def forbid_cleanup(*args, **kwargs):
    raise RuntimeError('ALREADY_EXECUTED: cleanup replay forbidden; reconcile final ledger only')
