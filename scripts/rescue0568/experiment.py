"""Bounded 0568 filter-only adaptation; never invokes downstream stages.
prepare: ONE offline CPU/native OneFormer call, immutable paired cache.
layer: original native AST filter/KMeans/mask writer with only sand exempted.
"""
import ast
import contextlib
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

ROOT = Path('/workspace/outputs/rescue-sand-0568-t_90e5c7bb')
PRODUCTION = Path('/workspace/LayerPano3D')
BATCH = Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
SCENE = BATCH/'LayerPano3D/photorealistic/index_0568'
PANO = SCENE/'stage_2_panodepth/payload/layering'
PARTIAL = SCENE/'.stage_3_autolayering.partial-6ead0b8eef5d480a93450473fa18ae22/payload/layering'
RGB = Path('/workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D/photorealistic/index_0568/stage_1_t2p/rgb.png')
RGB_SHA = 'cc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a'
NATIVE_SHA = '81696fd6c82c4ebb9f2ac16c0f66bafe23a5ea6133bbc8b74ae4d86c084faf14'
REVISION = '3a263017ca5c75adbea145f25f81b118243d4394'
MODEL = 'shi-labs/oneformer_coco_swin_large'
SEED = 42


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write(name, value):
    with (ROOT/name).open('x') as f:
        json.dump(value, f, indent=2)


def inventory(root):
    return {str(p): dict(bytes=p.stat().st_size, sha256=sha(p))
            for p in sorted(root.rglob('*')) if p.is_file()}


def native_parts(source):
    tree = ast.parse(source)
    branch = next(n for n in tree.body if isinstance(n, ast.If)
                  and ast.unparse(n.test) == "scene_type == 'indoor'")
    outdoor = branch.orelse[0]
    assert ast.unparse(outdoor.test) == "scene_type == 'outdoor'"
    bg = ast.literal_eval(outdoor.body[0].value)
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)
             and n.name in ('get_smooth_mask', 'draw_mask_overlay')]
    assert len(funcs) == 2
    start = next(i for i,n in enumerate(tree.body) if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Tuple) and ast.unparse(t) == '(panoptic_depths, panoptic_id, X, masks)' for t in n.targets))
    return bg, ast.Module(body=funcs+tree.body[start:], type_ignores=[])


def background(rescue, original):
    assert len(original) == len(set(original)) and all(x in original for x in (102,113,119))
    return [x for x in original if not (rescue and x == 102)]


def guard():
    import subprocess
    assert ROOT.is_dir() and ROOT.name == 'rescue-sand-0568-t_90e5c7bb'
    assert sha(RGB) == RGB_SHA
    assert sha(PRODUCTION/'gen_autolayering.py') == NATIVE_SHA
    native = Path(__file__).resolve().parents[2]/'gen_autolayering.py'
    assert sha(native) == NATIVE_SHA
    assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'], text=True).strip()
    writers=[]
    names={'native_compact.py','native_batch.py','gen_autolayering.py','gen_panodepth.py','gen_layerdata.py','run_layers_pasd.py','gen_traindata.py','run_layerpano.py','direct_pull.py','campaign_backup.py','campaign_recovery0920.py'}
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            if any(Path(x.decode()).name in names for x in p.read_bytes().split(b'\0')[:3] if x):
                writers.append(p.parent.name)
        except (OSError,UnicodeError):
            continue
    assert not writers, writers
    return native


def prepare(native):
    import numpy as np
    import torch
    import transformers
    from PIL import Image, ImageDraw
    from transformers import AutoProcessor, AutoModelForUniversalSegmentation
    assert os.environ['HF_HUB_OFFLINE'] == os.environ['TRANSFORMERS_OFFLINE'] == '1'
    assert os.environ['HF_HOME'] == '/workspace/layerpano3d-a6000/hf'
    cache = Path(os.environ['HF_HOME'])/'hub/models--shi-labs--oneformer_coco_swin_large'
    assert (cache/'refs/main').read_text().strip() == REVISION
    before = inventory(SCENE)
    assets = [RGB, PANO/'depth.npy', PARTIAL/'depth_pred.png', native]
    write('prepare-start.json', dict(pid=os.getpid(), utc=time.time(), argv=sys.argv,
          seed=SEED, checkpoint=inventory(cache/'snapshots'/REVISION),
          sources={str(p):dict(source_uri='vast://65255216'+str(p),sha256=sha(p),bytes=p.stat().st_size) for p in assets},
          historical_before=before, native_sha=NATIVE_SHA, code_sha=sha(__file__),
          limitation='New fixed-seed diagnostic, not historical prediction recovery.'))
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    image = Image.open(RGB).convert('RGB')
    processor = AutoProcessor.from_pretrained(MODEL, local_files_only=True)
    model = AutoModelForUniversalSegmentation.from_pretrained(MODEL, local_files_only=True)
    assert not model.training and str(next(model.parameters()).device) == 'cpu'
    assert {i:model.config.id2label[i] for i in (102,113,119)} == {102:'sand',113:'water-other',119:'sky-other-merged'}
    (ROOT/'resolved-model.json').write_text(model.config.to_json_string())
    processor.save_pretrained(ROOT/'resolved-processor')
    inputs=processor(images=image,task_inputs=['panoptic'],return_tensors='pt')
    processor.tokenizer.batch_decode(inputs.task_inputs)
    with torch.no_grad(): outputs=model(**inputs)
    assert all(bool(torch.isfinite(getattr(outputs,n)).all()) for n in ('class_queries_logits','masks_queries_logits'))
    result=processor.post_process_panoptic_segmentation(outputs,target_sizes=[image.size[::-1]])[0]
    segmentation=result['segmentation'].detach().cpu().numpy()
    np.save(ROOT/'segmentation.npy',segmentation)
    segments=result['segments_info']
    npixels=int(segmentation.size)
    rows=[dict(s,label=model.config.id2label[s['label_id']],pixels=int((segmentation==s['id']).sum())) for s in segments]
    sand=np.zeros_like(segmentation,dtype=bool)
    for s in segments:
        if s['label_id']==102: sand |= segmentation==s['id']
    assert int(sand.sum())>0, 'No sand: retain failure, do not reroll'
    Image.fromarray(sand.astype('uint8')*255).save(ROOT/'sand_mask.png')
    depth=np.load(PANO/'depth.npy')
    order_depth=np.array(Image.open(PARTIAL/'depth_pred.png'))
    assert depth.shape == order_depth.shape == segmentation.shape
    assert np.isfinite(depth).all() and np.isfinite(order_depth).all()
    def depth_view(a):
        a=(a-a.min())/(a.max()-a.min())
        return Image.fromarray((a*255).astype('uint8')).convert('RGB')
    rgb=np.array(image); overlay=rgb.copy()
    overlay[sand]=(rgb[sand]*.45+np.array([255,60,30])*.55).astype('uint8')
    panels=[('Original RGB',image),('Panodepth (relative)',depth_view(depth)),('Native ordering depth (reused)',depth_view(order_depth)),('Sand102 overlay (fresh fixed inference)',Image.fromarray(overlay))]
    sheet=Image.new('RGB',(1024,560),'#20232b');draw=ImageDraw.Draw(sheet)
    for i,(title,img) in enumerate(panels):
        x=(i%2)*512;y=(i//2)*280
        sheet.paste(img.resize((512,256)),(x,y+24));draw.text((x+8,y+6),title,fill='white')
    sheet.save(ROOT/'preflight-rgb-depth-sand.jpg',quality=95)
    ids={int(s['id']) for s in segments}; assigned=int(np.isin(segmentation,list(ids)).sum())
    assert before == inventory(SCENE)
    write('cache.json',dict(segments=segments,labels=model.config.id2label,segment_rows=rows,
          segmentation_sha=sha(ROOT/'segmentation.npy'),target_size=list(image.size[::-1]),
          assigned_pixels=assigned,unassigned_pixels=npixels-assigned,total_pixels=npixels,
          depth_stats={str(p):dict(min=float(a.min()),max=float(a.max()),finite=bool(np.isfinite(a).all())) for p,a in [(PANO/'depth.npy',depth),(PARTIAL/'depth_pred.png',order_depth)]},
          preprocessing='native processor/task=panoptic/default postprocessing thresholds',
          torch=torch.__version__,transformers=transformers.__version__,seed=SEED,
          native_sha=sha(native),historical_unchanged=True,utc=time.time()))


def layer(native):
    import numpy as np
    import torch
    import cv2
    from PIL import Image, ImageDraw
    from sklearn.cluster import KMeans
    cache=json.loads((ROOT/'cache.json').read_text())
    assert sha(ROOT/'segmentation.npy') == cache['segmentation_sha']
    pre=json.loads((ROOT/'prepare-start.json').read_text())
    assert inventory(SCENE)==pre['historical_before']
    for p,v in pre['sources'].items(): assert sha(p)==v['sha256']
    bg,tail=native_parts(native.read_text())
    write('layer-start.json',dict(pid=os.getpid(),utc=time.time(),argv=sys.argv,seed=SEED,
         baseline_bg=background(False,bg),rescue_bg=background(True,bg),
         semantic_diff='Only remove sand102 from outdoor bg list; reuse identical cached segmentation and original native depth_pred; execute unchanged native tail.'))
    segmentation=torch.from_numpy(np.load(ROOT/'segmentation.npy'))
    image=Image.open(RGB).convert('RGB'); w,h=image.size
    results={}
    for rescue in (False,True):
        name='rescue' if rescue else 'baseline'
        out=ROOT/name;out.mkdir()
        (out/'rgb.png').symlink_to(RGB)
        (out/'depth_pred.png').symlink_to(PARTIAL/'depth_pred.png')
        (out/'depth.npy').symlink_to(PANO/'depth.npy')
        random.seed(SEED);np.random.seed(SEED);torch.manual_seed(SEED)
        env=dict(np=np,torch=torch,cv2=cv2,random=random,Image=Image,KMeans=KMeans,os=os,
            h=h,w=w,segmentation=segmentation,segments_info=cache['segments'],
            model=SimpleNamespace(config=SimpleNamespace(id2label={int(k):v for k,v in cache['labels'].items()})),
            depth_array=np.array(Image.open(PARTIAL/'depth_pred.png')),
            image_array=np.array(image),args=SimpleNamespace(debug=False),
            bg_labels=background(rescue,bg),panoptic_dir=str(out))
        with (ROOT/(name+'-native.log')).open('x') as log,contextlib.redirect_stdout(log):
            exec(compile(tail,str(native),'exec'),env)
        masks=[]
        for p in sorted(out.glob('layer*/layer*_mask.png')):
            a=np.array(Image.open(p)); sm=np.array(Image.open(p.with_name(p.stem+'_smooth.png')))
            assert set(np.unique(a)) <= {0,255} and a.shape==(h,w) and a.any()
            masks.append(dict(path=str(p),sha256=sha(p),pixels=int((a>0).sum()),smooth_pixels=int((sm>0).sum())))
        union=np.zeros((h,w),dtype=bool)
        for m in masks: union |= np.array(Image.open(m['path']))>0
        # No unassigned pixel may become a raw layer pixel. Native smoothing may dilate.
        known_sand=np.zeros((h,w),dtype=bool)
        for s in cache['segments']:
            if s['label_id']==102:known_sand |= segmentation.numpy()==s['id']
        if rescue: assert np.array_equal(union,known_sand), 'Raw mask differs from retained sand'
        else: assert not union.any(), 'Baseline no longer zero'
        results[name]=dict(retained_layers=len(masks),raw_pixels=int(union.sum()),masks=masks,coverage=float(union.mean()),
            depth_finite=bool(np.isfinite(env['depth_array']).all()),
            native_exit=0,unassigned_added_to_raw_foreground=0)
    assert inventory(SCENE)==pre['historical_before']
    write('result.json',dict(results=results,cache_sha=sha(ROOT/'cache.json'),
        historical_unchanged=True,native_sha=sha(native),utc=time.time(),
        limitation='Nonzero layers show filter repair feasibility only; no inpainting/training/GS/render or valid 3D claim. Native smooth mask dilation is unchanged.'))
    sheet=Image.new('RGB',(1024,560),'#20232b');draw=ImageDraw.Draw(sheet)
    panels=[('RGB',image),('Baseline: 0 layers / 0 pixels',Image.new('RGB',(w,h))),
            ('Rescue: raw sand layer',Image.open(results['rescue']['masks'][0]['path']).convert('RGB')),
            ('Rescue: native layer overlay',Image.open(ROOT/'rescue/layer_mask_visualization.png').crop((0,h,w,2*h)))]
    for i,(title,img) in enumerate(panels):
        x=(i%2)*512;y=(i//2)*280;sheet.paste(img.resize((512,256)),(x,y+24));draw.text((x+8,y+6),title,fill='white')
    sheet.save(ROOT/'baseline-vs-rescue.jpg',quality=95)
    print(json.dumps(results),flush=True)


def main():
    import fcntl
    phase=sys.argv[1]; assert phase in ('prepare','layer')
    native=guard()
    with (BATCH/'.batch.lock').open('r') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        (prepare if phase=='prepare' else layer)(native)

if __name__=='__main__':main()
