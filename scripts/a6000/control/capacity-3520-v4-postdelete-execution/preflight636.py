"""Fresh no-write original white and remote project rules audit."""
import json
from pathlib import Path
from capacity_v2_prepare import source
R=Path(__file__).resolve().parent
x=source("from pathlib import Path; import json; print('RULES='+json.dumps({str(p):p.read_text() for p in [Path('/workspace/AGENTS.md'),Path('/workspace/LayerPano3D/AGENTS.md')] if p.exists()}))",'RULES=')
print('REMOTE_RULES',json.dumps(x))
text=(R/'audit_window626_white.py').read_text().replace('window626-white-audit.json','run636-white-audit.json')
exec(compile(text,str(R/'audit_window626_white.py'),'exec'),{'__file__':str(R/'audit_window626_white.py'),'__name__':'run636_readonly_white'})
