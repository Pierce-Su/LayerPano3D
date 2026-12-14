"""Exercise the EXACT generated white collector program on CPU fixtures only."""
import ast
import json
from pathlib import Path
import subprocess
import sys
from capacity_v2_prepare import bootstrap,CODE
R=Path(__file__).resolve().parent
sys.path.insert(0,str(CODE))
from test_capacity_3520_window import WindowTests
fixture=WindowTests('test_real_fullhash_all38_and_receipt')
fixture.setUp()
try:
    tree=ast.parse((R/'collect_window626.py').read_text())
    node=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='code' for t in n.targets))
    expression=compile(ast.Expression(node),'<actual-controller-program>','eval')
    def fixture_bootstrap(names):
        # Only fixture pins and root differ; all production control/hash code is
        # loaded from the exact frozen runtime, including the measured wrappers.
        return bootstrap(names)+f'\nimport capacity_3520_window as campaign\ncampaign.DATA_ROOT={str(fixture.nas)!r}\ncampaign.PINS_SHA256={__import__("offload_remote").digest(sorted(fixture.pins))!r}\n'
    snapshot=None;results=[]
    for action in ('collect','stability'):
        program=eval(expression,dict(bootstrap=fixture_bootstrap,action=action,server=fixture.server))
        payload=fixture.request if action=='collect' else snapshot
        result=subprocess.run([sys.executable,'-c',program],input=json.dumps(payload),text=True,capture_output=True,timeout=60)
        assert result.returncode==0,result.stderr
        snapshot=json.loads(result.stdout)
        fixture.validate(snapshot)
        events=[json.loads(line) for line in result.stderr.splitlines()]
        assert events[0]['event']=='start' and events[-1]['event']=='complete'
        results.append(dict(action=action,returncode=result.returncode,manifests=len(snapshot['responses']),files=snapshot['stability']['files'],stdout_bytes=len(result.stdout.encode()),events=len(events),request_unchanged=snapshot['request']==fixture.request))
    with (R/'window626-controller-fixture.json').open('x') as f:json.dump(results,f,indent=2)
    print(json.dumps(results,indent=2))
finally:
    fixture.doCleanups()
