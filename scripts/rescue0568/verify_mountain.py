"""Fresh-process verification and exact-cache native-tail confirmation.
The original detached layer runner wrote its own exit receipt. This additional
small native-tail-only execution captures the real child OS returncode. No
segmentation/depth inference, mask editing, seed reroll or new depth copies.
"""
import contextlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from types import SimpleNamespace
import experiment as e
from mountain import ROOT, polygon_mask, stats


def native_child():
    import datetime
    (ROOT/'native-confirmation-start.json').write_text(json.dumps(dict(pid=os.getpid(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat())))
    import fcntl
    import cv2
    import numpy as np
    import torch
    from PIL import Image
    from sklearn.cluster import KMeans
    with (e.BATCH/'.batch.lock').open('r') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        native=e.guard()
        cache=json.loads((e.ROOT/'cache.json').read_text())
        seg=np.load(e.ROOT/'segmentation.npy')
        m=np.array(Image.open(ROOT/'mountain-raw.png'))>0
        seg[m]=4
        labels={int(k):v for k,v in cache['labels'].items()};labels[124]='AGENT_MANUAL_cliff_upper_slope'
        image=Image.open(e.RGB).convert('RGB');w,h=image.size
        out=ROOT/'native-confirmation';out.mkdir()
        bg,tail=e.native_parts(native.read_text())
        random.seed(42);np.random.seed(42);torch.manual_seed(42)
        env=dict(np=np,torch=torch,cv2=cv2,random=random,Image=Image,KMeans=KMeans,os=os,
            h=h,w=w,segmentation=torch.from_numpy(seg),segments_info=cache['segments']+[dict(id=4,label_id=124,score=1.,was_fused=False)],
            model=SimpleNamespace(config=SimpleNamespace(id2label=labels)),
            depth_array=np.array(Image.open(e.PARTIAL/'depth_pred.png')),image_array=np.array(image),
            args=SimpleNamespace(debug=False),bg_labels=e.background(True,bg),panoptic_dir=str(out))
        exec(compile(tail,str(native),'exec'),env)
        for p in (ROOT/'native').glob('layer*/layer*_mask*.png'):
            assert e.sha(p)==e.sha(out/p.relative_to(ROOT/'native'))
        print('Exact original raw AND smooth native mask hashes reproduced; no inference')


def verify():
    import datetime
    import numpy as np
    from PIL import Image
    pre=json.loads((e.ROOT/'prepare-start.json').read_text())
    for p,v in pre['sources'].items():assert e.sha(p)==v['sha256']
    assert e.inventory(e.SCENE)==pre['historical_before']
    seg=np.load(e.ROOT/'segmentation.npy')
    ann=json.loads((ROOT/'annotation.json').read_text())
    masks={n:np.array(Image.open(ROOT/(n+'-raw.png')))>0 for n in ['sand','mountain']}
    assert np.array_equal(masks['sand'],seg==2)
    assert np.array_equal(masks['mountain'],polygon_mask(ann)&~np.isin(seg,[1,2,3]))
    assert not (masks['sand']&masks['mountain']).any()
    for n,m in masks.items():
        for label,arr in [('depth',np.load(e.PANO/'depth.npy')),('ordering-depth',np.array(Image.open(e.PARTIAL/'depth_pred.png')))]:
            a=np.load(ROOT/(n+'-'+label+'.npy'))
            assert np.isfinite(arr).all() and np.isfinite(a[m]).all()
            assert np.array_equal(a[m],arr[m]) and np.isnan(a[~m]).all()
        layer=ROOT/'native'/('layer0' if n=='sand' else 'layer1')
        i='0' if n=='sand' else '1'
        assert e.sha(ROOT/(n+'-raw.png'))==e.sha(layer/('layer'+i+'_mask.png'))
        assert e.sha(ROOT/(n+'-smooth.png'))==e.sha(layer/('layer'+i+'_mask_smooth.png'))
    decoded=0
    for p in ROOT.rglob('*'):
        if p.suffix in ['.png','.jpg'] and p.is_file():
            with Image.open(p) as im:im.load()
            decoded+=1
    qa=[]
    for name in ['rgb_spherical_check','distinct-overlay_spherical_check']:
        r=ROOT/name;manifest=json.loads((r/'manifest.json').read_text())
        assert manifest['input']['sha256']==e.sha(manifest['input']['path'])
        assert manifest['config']['layout']=='eight'
        assert manifest['config']['fov_horizontal_degrees']==manifest['config']['fov_vertical_degrees']==90
        assert [(v['yaw'],v['pitch']) for v in manifest['views']]==[(x,0) for x in range(0,360,45)]+[(0,90),(0,-90)]
        assert len(list(r.glob('*.png')))==10
        for v in manifest['outputs']:assert e.sha(r/v['path'])==v['sha256']
        qa.append(dict(folder=name,views=10,hashes_valid=True))
    p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--native-child'],capture_output=True,text=True)
    (ROOT/'native-confirmation.log').write_text(p.stdout+p.stderr)
    receipt=dict(actual_child_os_exit=p.returncode,command=p.args,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
          verification='fresh-process exact-mask/native-tail replay; no inference; identical native raw/smooth mask SHA',
          images_decoded=decoded,qa=qa,original_tree_unchanged=True,source_sha_valid=True,masked_depth_exact=True)
    (ROOT/'independent-verification.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt,indent=2))
    assert p.returncode==0,p.stdout+p.stderr


if __name__=='__main__':
    if '--native-child' in sys.argv:native_child()
    else:verify()
