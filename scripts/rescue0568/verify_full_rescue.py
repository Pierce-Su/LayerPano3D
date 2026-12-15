"""Post-run independent engineering verification and video contact sheets.
Runs only after true launcher OS exit0. No model, render or inference calls.
"""
import datetime as dt
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw
import imageio.v2 as imageio
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'a6000'))
import native_pilot as n
import experiment as e

ROOT=Path('/workspace/outputs/rescue-sand-mountain-full-0568-t_118fbaaf/io-corrected-run')
PARENT=Path('/workspace/outputs/rescue-sand-mountain-0568-t_96fe6f92')


def main():
    launcher=json.loads(Path('/workspace/rescue-sand-mountain-full-0568-t_118fbaaf-io-corrected-launch.json').read_text())
    assert launcher['status']=='exited' and launcher['actual_driver_os_exit']==0
    result=json.loads((ROOT/'result.json').read_text())
    protected=json.loads((ROOT/'protected-before.json').read_text())
    for p,v in protected.items(): assert e.inventory(Path(p))==v
    adapter=json.loads((ROOT/'source-adapter.json').read_text())
    for rel,v in adapter['source_inputs'].items():
        p=Path(v['uri'].removeprefix('vast://65255216'))
        assert e.sha(p)==v['sha256']
    assert e.inventory(ROOT/'data')==result['output_inventory']
    qa=ROOT/'engineering-review';qa.mkdir()
    checks={};jobs={}
    for stage in ('layerdata','sr','traindata','gs'):
        n.validate(stage,ROOT/'data');checks[stage]='native validator PASS'
    for p in sorted((ROOT/'logs').glob('*/exit.json')):
        jobs[p.parent.name]=json.loads(p.read_text());assert jobs[p.parent.name]['actual_child_os_exit']==0
    assert set(jobs)=={'layerdata','sr','traindata','gs','render360','renderzigzag'}
    for p in sorted((ROOT/'logs').glob('*/job.json')):jobs[p.parent.name]['job']=json.loads(p.read_text())
    final=Path(result['final_ply']);assert e.sha(final)==result['final_sha256']
    fields=['x','y','z','nx','ny','nz']+[f'f_dc_{i}' for i in range(3)]+[f'f_rest_{i}' for i in range(45)]+['opacity']+[f'scale_{i}' for i in range(3)]+[f'rot_{i}' for i in range(4)]
    layers={}
    for p in sorted((ROOT/'data/scene').glob('gsplat_layer*.ply')):
        v=n.ply_check(p,fields)
        q=np.stack([v[f'rot_{i}'] for i in range(4)],axis=1)
        assert ((q*q).sum(axis=1)>0).all()
        layers[p.name]=dict(vertices=len(v),bytes=p.stat().st_size,sha256=e.sha(p),degree=3,all_fields_finite=True)
    videos={};cameras={}
    for route,count,size,fps in [('360',160,2048,20),('zigzag',600,1024,30)]:
        cpath=ROOT/f'data/scene/camera_{route}.json';cam=json.loads(cpath.read_text())
        assert len(cam['poses'])==count
        rotations=np.asarray([x[0] for x in cam['poses']]);translations=np.asarray([x[1] for x in cam['poses']])
        assert rotations.shape==(count,3,3) and translations.shape==(count,3)
        assert np.isfinite(rotations).all() and np.isfinite(translations).all()
        assert np.allclose(np.linalg.det(rotations),1,atol=1e-5)
        assert np.allclose(rotations@rotations.transpose(0,2,1),np.eye(3),atol=1e-5)
        assert cam['width']==cam['height']==size and cam['fps']==fps
        assert Path(cam['input_ply'])==final
        cameras[route]=dict(path=str(cpath),sha256=e.sha(cpath),count=count,width=size,height=size,
                            fovx=cam['fovx'],fovy=cam['fovy'],fps=fps,all_poses_finite_rigid=True,input_ply=str(final))
        for prefix in ('renders','depths'):
            name=prefix+('_0deg.mp4' if route=='360' else '_zigzag.mp4');p=ROOT/'data/scene'/name
            selected=set(np.linspace(0,count-1,25,dtype=int).tolist());frames=[];seen=0
            with imageio.get_reader(str(p),format='ffmpeg') as reader:
                meta=reader.get_meta_data()
                assert abs(meta['fps']-fps)<.001
                for i,frame in enumerate(reader):
                    assert frame.shape==(size,size,3)
                    if i in selected: frames.append((i,Image.fromarray(frame)))
                    seen+=1
            assert seen==count and len(frames)==25
            sheet=Image.new('RGB',(1280,1400),'#20232b');draw=ImageDraw.Draw(sheet)
            for k,(i,img) in enumerate(frames):
                x=k%5*256;y=k//5*280
                draw.text((x+5,y+5),f'{name} frame {i}',fill='white')
                sheet.paste(img.resize((256,256)),(x,y+24))
            contact=qa/(name+'.contact.jpg');sheet.save(contact,quality=94)
            videos[name]=dict(path=str(p),bytes=p.stat().st_size,sha256=e.sha(p),frames_decoded=seen,
                  width=size,height=size,fps=fps,sampled_indices=sorted(selected),contact=str(contact))
    # Preserve original depth cached pixel values and untouched raw source membership.
    d=np.load(e.PANO/'depth.npy');order=np.array(Image.open(e.PARTIAL/'depth_pred.png'))
    for name in ('sand','mountain'):
        mask=np.array(Image.open(PARENT/(name+'-raw.png')))>0
        for suffix,source in [('depth',d),('ordering-depth',order)]:
            saved=np.load(PARENT/(name+'-'+suffix+'.npy'))
            assert np.array_equal(saved[mask],source[mask]) and np.isnan(saved[~mask]).all()
    report=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),launcher=launcher,jobs=jobs,checks=checks,
         source_inputs=adapter['source_inputs'],source_protected_trees_exact=True,source_original_depth_exact=True,
         all_output_inventory_exact=True,final_ply=str(final),plys=layers,cameras=cameras,videos=videos,
         visual_status='pending agent inspection of four contact sheets; engineering PASS is not visual acceptance',
         provenance=adapter['provenance'],no_boundary_candidate=True)
    (qa/'verification.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
