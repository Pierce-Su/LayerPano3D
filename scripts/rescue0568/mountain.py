"""One-shot auxiliary manual masks + unchanged native depth ordering tail.
No inference, downstream stages, replacement clustering or depth manipulation.
"""
import contextlib
import datetime
import fcntl
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from types import SimpleNamespace
import experiment as e

ROOT = Path('/workspace/outputs/rescue-sand-mountain-0568-t_96fe6f92')
ANNOTATION = Path(__file__).with_name('mountain-polygons.json')


def polygon_mask(annotation):
    import numpy as np
    from PIL import Image, ImageDraw
    image = Image.new('L', tuple(annotation['image_size_wh']))
    draw = ImageDraw.Draw(image)
    for item in annotation['polygons']:
        draw.polygon([tuple(v) for v in item['vertices']], fill=255)
    return np.array(image) > 0


def stats(a):
    import numpy as np
    assert len(a) and np.isfinite(a).all()
    b = np.sort(a)
    return dict(pixels=int(a.size), min=float(a.min()), max=float(a.max()),
                mean=float(a.mean()), std=float(a.std()),
                quantiles=dict(zip(['p0','p25','p50','p75','p100'],
                                   [float(x) for x in np.quantile(a,[0,.25,.5,.75,1])])),
                native_statistic=float(b[int(len(b)*.25):].mean()),
                unique_values=int(np.unique(a).size))


def panel(path, panels):
    from PIL import Image, ImageDraw
    rows=(len(panels)+1)//2
    sheet=Image.new('RGB',(1536,408*rows),'#20232b');d=ImageDraw.Draw(sheet)
    for i,(title,img) in enumerate(panels):
        x=i%2*768;y=i//2*408
        sheet.paste(img.convert('RGB').resize((768,384)),(x,y+24))
        d.text((x+7,y+7),title,fill='white')
    sheet.save(path,quality=95)


def execute():
    import cv2
    import numpy as np
    import torch
    from PIL import Image
    from sklearn.cluster import KMeans
    t=time.time()
    assert not ROOT.exists(), 'Refuse replay into existing namespace'
    lock=(e.BATCH/'.batch.lock').open('r')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    native=e.guard()  # original guard checks source, GPU, known writers, pinned native
    source=json.loads((e.ROOT/'prepare-start.json').read_text())
    for p,v in source['sources'].items(): assert e.sha(p)==v['sha256']
    assert e.inventory(e.SCENE)==source['historical_before']
    frozen=e.inventory(e.ROOT)
    ROOT.mkdir()
    def write(name,obj):
        with (ROOT/name).open('x') as f: json.dump(obj,f,indent=2)
    write('start.json',dict(pid=os.getpid(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
          argv=sys.argv,code_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
          command='source /workspace/layerpano3d-a6000/env.sh; python scripts/rescue0568/mountain.py',
          source_receipt=source['sources'],cache_sha=e.sha(e.ROOT/'cache.json'),
          annotation_sha=e.sha(ANNOTATION),native_sha=e.sha(native),seed=42,
          scope='auxiliary agent-manual polygons + cached native AST tail, NOT full native stage3'))
    ann=json.loads(ANNOTATION.read_text());write('annotation.json',ann)
    assert e.sha(e.RGB)==ann['source_rgb_sha256']
    cache=json.loads((e.ROOT/'cache.json').read_text())
    assert e.sha(e.ROOT/'segmentation.npy')==cache['segmentation_sha']
    seg=np.load(e.ROOT/'segmentation.npy');sand=seg==2
    assert e.sha(e.ROOT/'sand_mask.png')==e.sha(e.ROOT/'rescue/layer0/layer0_mask.png')
    poly=polygon_mask(ann); mountain=poly & ~np.isin(seg,[1,2,3])
    assert sand.any() and mountain.any() and not (sand&mountain).any()
    rgb=Image.open(e.RGB).convert('RGB');a=np.array(rgb);h,w=seg.shape
    assert (w,h)==tuple(ann['image_size_wh'])
    depth=np.load(e.PANO/'depth.npy');ordering=np.array(Image.open(e.PARTIAL/'depth_pred.png'))
    assert depth.shape==ordering.shape==seg.shape
    assert np.isfinite(depth).all() and np.isfinite(ordering).all()
    masks={'sand':sand,'mountain':mountain};smooth={};metrics={}
    bg,tail=e.native_parts(native.read_text())
    env={};exec(compile(type(tail)(body=tail.body[:2],type_ignores=[]),str(native),'exec'),dict(np=np,cv2=cv2,random=random),env)
    for name,m in masks.items():
        sm=env['get_smooth_mask'](m);smooth[name]=sm
        Image.fromarray(m.astype('uint8')*255).save(ROOT/(name+'-raw.png'))
        Image.fromarray(sm.astype('uint8')*255).save(ROOT/(name+'-smooth.png'))
        # Masked numeric files retain ALL original per-pixel values inside the mask.
        for suffix,arr in [('depth',depth),('ordering-depth',ordering)]:
            masked=np.where(m,arr,np.nan);np.save(ROOT/(name+'-'+suffix+'.npy'),masked)
            assert np.array_equal(masked[m],arr[m])
        metrics[name]=dict(raw_pixels=int(m.sum()),smooth_pixels=int(sm.sum()),
             raw_class_pixels={str(v):int((m&(seg==v)).sum()) for v in np.unique(seg)},
             smooth_class_pixels={str(v):int((sm&(seg==v)).sum()) for v in np.unique(seg)},
             panodepth=stats(depth[m]),native_ordering_depth=stats(ordering[m]),
             raw_seam_xor_pixels=int((m[:,0]!=m[:,-1]).sum()),
             smooth_seam_xor_pixels=int((sm[:,0]!=sm[:,-1]).sum()))
    # Explicit auxiliary segment4/class124; never pretend this came from OneFormer.
    augmented=seg.copy();augmented[mountain]=4
    segments=cache['segments']+[dict(id=4,label_id=124,score=1.0,was_fused=False)]
    labels={int(k):v for k,v in cache['labels'].items()};labels[124]='AGENT_MANUAL_cliff_upper_slope'
    out=ROOT/'native';out.mkdir()
    for name,p in [('rgb.png',e.RGB),('depth.npy',e.PANO/'depth.npy'),('depth_pred.png',e.PARTIAL/'depth_pred.png')]: (out/name).symlink_to(p)
    random.seed(42);np.random.seed(42);torch.manual_seed(42)
    env=dict(np=np,torch=torch,cv2=cv2,random=random,Image=Image,KMeans=KMeans,os=os,
         h=h,w=w,segmentation=torch.from_numpy(augmented),segments_info=segments,
         model=SimpleNamespace(config=SimpleNamespace(id2label=labels)),
         depth_array=ordering,image_array=a,args=SimpleNamespace(debug=False),
         bg_labels=e.background(True,bg),panoptic_dir=str(out))
    with (ROOT/'native.log').open('x') as log,contextlib.redirect_stdout(log):
        exec(compile(tail,str(native),'exec'),env)
    native_layers=[]
    for p in sorted(out.glob('layer*/layer*_mask.png')):
        m=np.array(Image.open(p))>0
        native_layers.append(dict(path=str(p),pixels=int(m.sum()),
              membership={n:int((m&v).sum()) for n,v in masks.items()},sha256=e.sha(p)))
    assert sum(r['pixels'] for r in native_layers)==int((sand|mountain).sum())
    overlay=a.copy()
    overlay[sand]=(a[sand]*.5+np.array([255,110,20])*.5).astype('uint8')
    overlay[mountain]=(a[mountain]*.5+np.array([20,225,255])*.5).astype('uint8')
    Image.fromarray(overlay).save(ROOT/'distinct-overlay.png')
    smover=a.copy()
    for name,col in [('sand',[255,110,20]),('mountain',[20,225,255])]:
        m=smooth[name];smover[m]=(a[m]*.5+np.array(col)*.5).astype('uint8')
    smover[smooth['sand']&smooth['mountain']]=[255,0,255]
    panel(ROOT/'comparison.jpg',[('Original RGB (unchanged)',rgb),('RAW: orange sand / cyan AGENT-MANUAL mountain',Image.fromarray(overlay)),
         ('Native SMOOTH: magenta = overlap',Image.fromarray(smover)),('Original native ordering depth',Image.fromarray((ordering/65535*255).astype('uint8')))])
    # One shared depth display scale per source, never a flat semantic plane.
    for name,m in masks.items():
        panels=[]
        for label,mask in [('raw',m),('native smooth',smooth[name])]:
            over=a.copy();over[mask]=(a[mask]*.45+np.array([20,225,255])*.55).astype('uint8')
            panels.append((name+' '+label,Image.fromarray(over)))
        for label,arr in [('panodepth',depth),('native ordering',ordering)]:
            v=np.zeros((h,w,3),dtype='uint8');g=((arr-arr.min())/(arr.max()-arr.min())*255).astype('uint8');v[m]=np.repeat(g[:,:,None],3,axis=2)[m]
            panels.append((name+' '+label+' (global source scale)',Image.fromarray(v)))
        panel(ROOT/(name+'-raw-smooth-depth.jpg'),panels)
    raw_union=sand|mountain
    for n in ['segmentation.npy','cache.json']:
        assert e.sha(e.ROOT/n)==frozen[str(e.ROOT/n)]['sha256']
    assert e.inventory(e.ROOT)==frozen
    assert e.inventory(e.SCENE)==source['historical_before']
    write('result.json',dict(metrics=metrics,polygon_pixels=int(poly.sum()),
          polygon_excluded_known_classes={str(v):int((poly&(seg==v)).sum()) for v in [1,2,3]},
          raw_overlap=int((sand&mountain).sum()),smooth_overlap=int((smooth['sand']&smooth['mountain']).sum()),
          native_layers=native_layers,sorted_panoptic=[env['panoptic_id'][i] for i in env['sorted_indices']],
          panoptic_depths=[float(x) for x in env['panoptic_depths']],
          native_cluster_centers=env['cluster_centers'].tolist(),native_cluster_labels=env['y_kmeans'].tolist(),
          original_and_sand_tree_unchanged=True,depth_finite=True,depth_values_unchanged=True,
          annotation_source='agent-manual conservative incomplete polygons; exclusion by existing known labels',
          ordering_convention='native depth_pred higher=nearer (DepthAnything relative inverse depth); sorted ascending then reverse layer indices; statistic mean of sorted values after bottom quartile removed',
          limitations=['semantic masks do not guarantee disjoint depth distributions','native smooth is unconstrained and not wrap-aware','no downstream/valid3D claim','manual score1 is adapter metadata, NOT model confidence'],
          seconds=time.time()-t,exit=0))
    write('exit.json',dict(pid=os.getpid(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),exit=0))
    print((ROOT/'result.json').read_text(),flush=True)


if __name__=='__main__': execute()
