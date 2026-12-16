"""Independent NAS-only closure/media/source-restore acceptance.

Run on white. No minipc access is used. Reconstructs only the small published
bare git metadata using hardlinks, not another scene snapshot.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import subprocess

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(root,rel):
    q=PurePosixPath(rel);assert not q.is_absolute() and '..' not in q.parts
    p=root/str(q)
    for a in [p,*p.parents]:assert not a.is_symlink(),str(a)
    assert p.is_file(),str(p)
    return p

def ply(p):
    widths={'char':1,'uchar':1,'int8':1,'uint8':1,'short':2,'ushort':2,'int16':2,'uint16':2,'int':4,'uint':4,'int32':4,'uint32':4,'float':4,'float32':4,'double':8,'float64':8}
    n=None;stride=0;fmt=None;elements=[]
    with p.open('rb') as f:
        assert f.readline()==b'ply\n'
        for _ in range(300):
            line=f.readline().decode('ascii').strip()
            if line=='end_header':break
            words=line.split()
            if not words:continue
            if words[0]=='format':fmt=words[1]
            if words[0]=='element':elements.append(words[1]);n=int(words[2])
            if words[0]=='property':assert len(words)==3;stride+=widths[words[1]]
        else:raise AssertionError('PLY header too large')
        offset=f.tell()
    assert fmt in ('binary_little_endian','binary_big_endian') and elements==['vertex'] and n and stride
    assert p.stat().st_size==offset+n*stride,'truncated/extra PLY '+str(p)
    return dict(vertices=n,properties_bytes=stride,bytes=p.stat().st_size,format=fmt)

def finite(x):
    if isinstance(x,dict):return all(finite(v) for v in x.values())
    if isinstance(x,list):return all(finite(v) for v in x)
    if isinstance(x,(float,int)):return math.isfinite(x)
    return True

def npy_pose(p):
    import ast,struct
    with p.open('rb') as f:
        assert f.read(6)==b'\x93NUMPY'
        version=f.read(2);assert version[0] in (1,2)
        n=struct.unpack('<H' if version[0]==1 else '<I',f.read(2 if version[0]==1 else 4))[0]
        header=ast.literal_eval(f.read(n).decode('latin1'))
        assert header['shape']==(4,4) and not header['fortran_order']
        desc=header['descr'];assert desc in ('<f8','<f4','>f8','>f4')
        raw=f.read();values=struct.unpack(desc[0]+('16d' if desc[-1]=='8' else '16f'),raw)
        assert all(math.isfinite(v) for v in values)
        assert all(abs(a-b)<1e-6 for a,b in zip(values[-4:],[0,0,0,1]))
    return True

def verify(root,prov):
    root=Path(root);mapping=safe(root,prov+'/portable.json');d=json.loads(mapping.read_text())
    assert len(d['groups'])==10
    unique={}
    for e in d['originals']+d['logical']:
        rel=e['nas_relative'];expected=(e['bytes'],e['sha256'])
        if rel in unique:assert unique[rel]==expected
        else:unique[rel]=expected
    verified=[]
    for i,(rel,(size,h)) in enumerate(unique.items()):
        p=safe(root,rel);s=p.stat();assert s.st_size==size and sha(p)==h,rel
        assert (s.st_size,s.st_mtime_ns,s.st_ino)==(p.stat().st_size,p.stat().st_mtime_ns,p.stat().st_ino)
        verified.append(dict(nas_relative=rel,bytes=size,sha256=h))
        if i%500==0:print(json.dumps(dict(event='closure_progress',files=i,total=len(unique))),flush=True)
    # New canonical stage references must resolve entirely from methodroot, even
    # if a cross-stage/control duplicate has its owner in a different scene.
    for stage in d['stage_indexes']:
        idx=json.loads(safe(root,stage['nas_relative']).read_text())
        scene=next(g['scene'] for g in d['groups'] if g['name']==stage['group'])
        for e in idx['files'].values():
            rel=os.path.normpath(scene+'/'+e['canonical']);p=safe(root,rel)
            assert rel in unique and unique[rel]==(e['size'],e['sha256'])
            assert not e['uri'].startswith(('/', 'file:', 'vast:', 'ssh:'))
    groups=[]
    for g in d['groups']:
        aliases=[e for e in d['logical'] if e['group']==g['name']]
        finals=[e for e in aliases if e['stage']=='stage_7_gs' and PurePosixPath(e['logical']).name.startswith('gsplat_layer') and e['logical'].endswith('.ply')]
        movies_by_name={PurePosixPath(e['logical']).name:e for e in aliases if e['stage'] in ('stage_8_render360','stage_9_renderzigzag') and e['logical'].endswith('.mp4')}
        movies=list(movies_by_name.values())
        cameras=[e for e in aliases if e['stage'] in ('stage_8_render360','stage_9_renderzigzag') and PurePosixPath(e['logical']).name.startswith('camera_') and e['logical'].endswith('.json')]
        is_pilot=g['name'].startswith('pilot-')
        assert len(finals)>=2 and len(movies)==4 and (len(cameras)==2 or (is_pilot and not cameras)),(g['name'],len(finals),len(movies),len(cameras))
        final_info=[dict(logical=e['logical'],nas_relative=e['nas_relative'],sha256=e['sha256'],**ply(safe(root,e['nas_relative']))) for e in finals]
        camera_info={}
        for e in cameras:
            cam=json.loads(safe(root,e['nas_relative']).read_text());assert finite(cam) and len(cam['poses'])>0
            for rotation,translation in cam['poses']:
                assert len(rotation)==3 and all(len(row)==3 for row in rotation) and len(translation)==3
            camera_info[e['stage']]=dict(poses=len(cam['poses']),nas_relative=e['nas_relative'])
        training=[e for e in aliases if e['stage']=='stage_6_traindata' and '/transform_matrix_' in e['logical'] and e['logical'].endswith('.npy')]
        assert len(training)==24*len(finals),(g['name'],len(training),len(finals))
        for e in training:npy_pose(safe(root,e['nas_relative']))
        camera_info['training']=dict(poses=len(training),format='original finite 4x4 NPY',nas_relative=[e['nas_relative'] for e in training])
        if is_pilot:
            camera_info['rendering']=dict(serialized_camera_json=False,explanation='Historical pilot renderer did not emit camera JSON; exact source recipe recovered from pinned runtime commit below, not fabricated original poses.')
        movie_info=[]
        for e in movies:
            r=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,nb_frames,r_frame_rate','-of','json',str(safe(root,e['nas_relative']))],capture_output=True,text=True,check=True)
            stream=json.loads(r.stdout)['streams'][0];assert stream['width']>0 and stream['height']>0
            camera_stage='stage_9_renderzigzag' if '_zigzag.mp4' in e['logical'] else 'stage_8_render360'
            expected_frames=camera_info[camera_stage]['poses'] if cameras else (600 if camera_stage=='stage_9_renderzigzag' else 160)
            assert int(stream['nb_frames'])==expected_frames,(e['logical'],stream,camera_info)
            movie_info.append(dict(logical=e['logical'],nas_relative=e['nas_relative'],bytes=e['bytes'],sha256=e['sha256'],stream=stream))
        refs=[e for e in d['originals'] if e['group']==g['name']]
        distinct={e['nas_relative']:e['bytes'] for e in refs}
        groups.append(dict(**g,logical_aliases=len(aliases),source_refs=len(refs),referenced_physical_files=len(distinct),referenced_bytes=sum(distinct.values()),final_ply=final_info,movies=movie_info,cameras=camera_info))
        print(json.dumps(dict(event='scene_verified',group=g['name'],ply=len(final_info),movies=len(movie_info))),flush=True)
    prefix='/workspace/local-preservation-evidence/published.git/'
    repo=root/prov/'restore-check'/'published.git'
    git_rows=[e for e in d['originals'] if e['source'].startswith(prefix)]
    assert git_rows
    for e in git_rows:
        rel=e['source'][len(prefix):];q=PurePosixPath(rel);assert not q.is_absolute() and '..' not in q.parts
        dest=repo/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():assert sha(dest)==e['sha256']
        else:os.link(safe(root,e['nas_relative']),dest)
    fsck=subprocess.run(['git','--git-dir='+str(repo),'fsck','--full'],capture_output=True,text=True)
    assert fsck.returncode==0,fsck.stderr
    import re
    for group in groups:
        if not group['name'].startswith('pilot-'):continue
        logfile='/workspace/full-pilot-t_3145e4dc/'+str(int(group['index']))+'.log'
        row=next(e for e in d['originals'] if e['source']==logfile)
        heads=set(re.findall(r'"repo_head"\s*:\s*"([0-9a-f]{40})"',safe(root,row['nas_relative']).read_text()))
        assert len(heads)==1;head=next(iter(heads));recipes=[]
        for file in ['rendering/render_video_360.py','rendering/render_video_zigzag.py','scene/cameras.py']:
            result=subprocess.run(['git','--git-dir='+str(repo),'show',head+':'+file],capture_output=True,check=True)
            recipes.append(dict(commit=head,path=file,bytes=len(result.stdout),sha256=hashlib.sha256(result.stdout).hexdigest()))
        group['cameras']['rendering']['recoverable_source_recipes']=recipes
        group['cameras']['rendering']['runtime_log']=row['nas_relative']
    history_row=next(e for e in d['originals'] if e['source'].endswith('/pre-destroy-65255216/nas-proof-index.json'))
    history=json.loads(safe(root,history_row['nas_relative']).read_text());old={str(e['index']).zfill(4) for e in history['scenes']}
    native={g['index'] for g in d['groups'] if g['classification']=='native'}
    assert len(old)==60 and len(native)==9 and not old&native and '0568' not in old|native
    report=dict(status='NAS_ONLY_RESTORE_VERIFIED',utc=dt.datetime.now(dt.timezone.utc).isoformat(),mapping_sha256=sha(mapping),groups=groups,
        unique_referenced_files=len(unique),unique_referenced_bytes=sum(x[0] for x in unique.values()),original_refs=len(d['originals']),logical_aliases=len(d['logical']),stage_indexes=len(d['stage_indexes']),
        native_coverage=dict(historical_accepted=sorted(old),new_full_verified=sorted(native),total=len(old|native),native_0568='method_failed',historical_payload_rehashed=False),
        assisted_coverage=dict(index='0568',classification='manual-assisted',count=1),git_restore=dict(files=len(git_rows),fsck_exit=fsck.returncode,stdout=fsck.stdout,stderr=fsck.stderr),verified_entries=verified,
        cleanup_performed=False,source_access='NAS only; no minipc, original Vast or other host required',
        limitations=['Historical original controls contain parent host paths; they are evidence, not active recovery dependencies. Use portable.json nas_relative and stage_indexes.','Native60 payload acceptance inherited from indexed receipts, not newly rehashed.'])
    target=root/prov/'nas-only-acceptance.json';raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
    if target.exists():assert target.read_bytes()==raw
    else:
        with target.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(event='acceptance',path=str(target),sha256=sha(target),native=69,assisted=1,groups=len(groups))),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root');ap.add_argument('prov');a=ap.parse_args();verify(a.root,a.prov)
