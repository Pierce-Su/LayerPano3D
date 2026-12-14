"""Task-local v3 staging using previously reviewed staging routine.

AFTER new exact-version review only. Does NOT run stage3520_metadata, replace
installed sidecars, activate the source shim, collect hashes, delete or launch.
"""
import hashlib
import json
from pathlib import Path
import execute3520 as existing

R=Path(__file__).resolve().parent
D=R/'capacity-3520-v3-7200'
E=R/'capacity-3520-v3-7200-execution'

def main():
    for name,want in json.loads((D/'freeze.json').read_text()).items():
        assert hashlib.sha256((D/name).read_bytes()).hexdigest()==want
    existing.D=D
    existing.E=E
    E.mkdir(exist_ok=True)
    existing.d=json.loads((D/'deployment.json').read_text())
    existing.p=json.loads((D/'plan.json').read_text())
    existing.a=json.loads((D/'archive.json').read_text())
    existing.candidate=json.loads((D/'exact-cleanup-candidate.json').read_text())
    assert existing.d['identity']=='5a03657e0a5d4b547144881098f0e949d67443c971185b5ac8d73deb6b103433'
    assert existing.d['commit']=='d14fb5283f8533d357d7d1976913d8200733a10c'
    assert existing.d['candidate_sha256']=='c0a88563ed1cfc8ed2e0f3ad78cb1d022c1ad3a3a36012e69851b2809c226b1e'
    assert not (E/'staged.json').exists(),'Already staged: reconcile, NEVER replay'
    existing.stage()

if __name__=='__main__':main()
