from pathlib import Path
import json,time,hashlib
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
review=dict(reviewer='developer agent visual inspection (not human approval)',utc=time.time(),
 images={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['preflight-rgb-depth-sand.jpg','baseline-vs-rescue.jpg','native-smoothing-caveat.jpg']},
 verdict='Bounded filter repair demonstrated; downstream scientific validity NOT established',
 observed='Raw mask plausibly follows dark-sand foreground shore; excludes lake interior/sky. Cliffs/grass/most rocks absent. Native smoothed mask has visible added rim toward water/grass; known neighboring unassigned/water coverage is NOT a semantic reassignment. No full spherical or 3D QA.',
 limits='One fixed realization, no threshold/class sweep. Original method_failed unchanged. No downstream stages authorized or executed.')
(root/'final-visual-review.json').open('x').write(json.dumps(review,indent=2))
print((root/'final-visual-review.json').read_text())
