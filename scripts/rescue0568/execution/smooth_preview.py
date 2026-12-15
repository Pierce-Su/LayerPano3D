from pathlib import Path
import subprocess
root=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
code='''from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
r=Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
raw=np.array(Image.open(r/'rescue/layer0/layer0_mask.png'))>0
smooth=np.array(Image.open(r/'rescue/layer0/layer0_mask_smooth.png'))>0
im=np.array(Image.open(r/'rescue/rgb.png').convert('RGB'));a=im.copy();a[raw]=(a[raw]*.45+np.array([30,220,60])*.55).astype('uint8');a[smooth&~raw]=[255,50,30];a[raw&~smooth]=[40,130,255]
sheet=Image.new('RGB',(1024,560),'#20232b');draw=ImageDraw.Draw(sheet)
for i,(title,img) in enumerate([('Native raw sand mask',Image.fromarray(raw.astype('uint8')*255).convert('RGB')),('Unchanged native smoothed mask',Image.fromarray(smooth.astype('uint8')*255).convert('RGB')),('Green raw; red added; blue lost',Image.fromarray(a)),('RGB reference',Image.fromarray(im))]):
 x=i%2*512;y=i//2*280;sheet.paste(img.resize((512,256)),(x,y+24));draw.text((x+8,y+6),title,fill='white')
sheet.save(r/'native-smoothing-caveat.jpg',quality=95)
'''
p=subprocess.run(['/bin/bash','-lc','source /workspace/layerpano3d-a6000/env.sh; /workspace/layerpano3d-a6000/venv/bin/python -c '+__import__('shlex').quote(code)],capture_output=True,text=True,timeout=30)
print(p.stdout,p.stderr);p.check_returncode()
