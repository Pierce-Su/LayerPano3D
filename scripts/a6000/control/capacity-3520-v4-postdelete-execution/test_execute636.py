import ast,json
from pathlib import Path
r=Path(__file__).resolve().parent
line=(r/'run636-preflight.log').read_text().splitlines()[0]
x=json.loads(line.removeprefix('REMOTE_RULES '))
(r/'run636-remote-guide.txt').write_text('\n'.join(x.values()))
import execute636 as e
assert e.d['base'] in e.COMMON and e.old.d['base'] in e.COMMON
assert 'request='+repr(e.request) in e.COMMON
assert 'identity='+repr(e.d['identity']) in e.COMMON
assert repr(e.d['commit']) in e.COMMON
assert 'def cleanup' not in Path(e.__file__).read_text()
assert 'unlink(' not in Path(e.__file__).read_text()
ast.parse(e.COMMON)
print('COMMON_SYNTAX_AND_BINDINGS_PASS; NO_DELETE_ENTRY')
# Capture/compile every generated remote statement without executing remote writes.
results=[]
e.run=lambda code,label: (ast.parse(code),results.append((label,len(code))))
for action in (e.freshsource,):action()
print('SOURCE_GENERATED_SYNTAX_PASS',results)
