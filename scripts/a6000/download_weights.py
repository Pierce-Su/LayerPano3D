import os,json,hashlib,urllib.request,zipfile,shutil,time
from pathlib import Path
from huggingface_hub import HfApi,hf_hub_download,get_hf_file_metadata,hf_hub_url
r=Path('/workspace/layerpano3d-a6000');repo=Path('/workspace/LayerPano3D');api=HfApi(); manifest=[]; errors=[]
def save():
 (r/'weights-manifest.json').write_text(json.dumps({'files':manifest,'errors':errors},indent=2))
def digest(p,alg='sha256'):
 h=hashlib.new(alg)
 if alg=='sha1':h.update(('blob '+str(p.stat().st_size)+'\0').encode())
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def link(dst,src):
 dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.is_dir() and not dst.is_symlink():
  for p in src.rglob('*'):
   if p.is_file():
    d=dst/p.relative_to(src);d.parent.mkdir(parents=True,exist_ok=True)
    if d.exists():assert digest(d)==digest(p),str(d)
    else:d.symlink_to(p)
 elif dst.exists() or dst.is_symlink():
  assert dst.resolve()==src.resolve(),str(dst)
 else:dst.symlink_to(src)
def fetch(rid,revision,select,dest=None):
 try:
  info=api.model_info(rid,revision=revision,files_metadata=True)
  chosen=[s for s in info.siblings if select(s.rfilename)]
  assert chosen,rid
  print('SELECT',rid,info.sha,len(chosen),sum(s.size or 0 for s in chosen),flush=True)
  if 'FLUX' in rid:
   s=next(s for s in chosen if s.rfilename.endswith('.safetensors')); get_hf_file_metadata(hf_hub_url(rid,s.rfilename,revision=info.sha))
  for s in chosen:
   if shutil.disk_usage('/workspace').free < 100*1024**3:raise RuntimeError('100GiB headroom guard')
   p=Path(hf_hub_download(rid,s.rfilename,revision=info.sha))
   expected=s.lfs.sha256 if s.lfs else s.blob_id;alg='sha256' if s.lfs else 'sha1'
   actual=digest(p,alg);assert actual==expected,(rid,s.rfilename)
   entry={'repo':rid,'revision':info.sha,'file':s.rfilename,'bytes':p.stat().st_size,'algorithm':alg,'expected':expected,'actual':actual,'path':str(p)}
   manifest.append(entry);save();print('VERIFIED',rid,s.rfilename,p.stat().st_size,flush=True)
  snap=p.parents[len(Path(s.rfilename).parts)-1]
  if dest:link(repo/dest,snap)
  return snap
 except Exception as e:
  item={'repo':rid,'exception':type(e).__name__,'http':getattr(getattr(e,'response',None),'status_code',None)};errors.append(item);save();print('ERROR',json.dumps(item),flush=True)
# Only active inference components; no EMA/fp16 duplicates or optimizer/scaler artifacts.
fetch('depth-anything/Depth-Anything-V2-Large','main',lambda f:f=='depth_anything_v2_vitl.pth')
fetch('lllyasviel/Annotators','main',lambda f:f=='ControlNetLama.pth')
fetch('ysmikey/Layerpano3D-FLUX-Panorama-LoRA','ce929a50a53b865f91309cac8154fe7994c7b639',lambda f:f=='lora_hubs/pano_lora_720*1440_v1.safetensors')
fetch('Johanan0528/Infusion','83c7eb648bb8e01ae27d4dfbc12638ca564bfcf2',lambda f:f.startswith(('scheduler/','text_encoder/','tokenizer/','unet/','vae/')) and not f.endswith('.bin'),'checkpoints/Infusion')
fetch('stable-diffusion-v1-5/stable-diffusion-v1-5','451f4fe16113bff5a5d2269ed5ad43b0592e9a14',lambda f:f.startswith(('scheduler/','text_encoder/','tokenizer/','vae/','feature_extractor/')) and not f.endswith('.bin') and '.fp16.' not in f,'checkpoints/pasd/stable-diffusion-v1-5')
p=fetch('yangtao9009/PASD','9c7c980143c6702c887b4a15d1675b0dd2a8acfd',lambda f:f.startswith('pasd/checkpoint-100000/') and not f.endswith('scaler.pt'))
if p:link(repo/'checkpoints/pasd/checkpoint-100000',p/'pasd/checkpoint-100000')
fetch('laion/mscoco_finetuned_CoCa-ViT-L-14-laion2B-s13B-b90k','f895105fb18cf5ea3ba7a1172966e4cc0ad8d743',lambda f:f in ['open_clip_config.json','open_clip_pytorch_model.bin'])
fetch('shi-labs/oneformer_coco_swin_large','3a263017ca5c75adbea145f25f81b118243d4394',lambda f:f.endswith(('.json','.txt','.bin')) and not f.startswith('.'))
fetch('llava-hf/llava-1.5-7b-hf','b234b804b114d9e37bb655e11cbbb5f5e971b7a9',lambda f:f.endswith(('.json','.model','.safetensors')))
fetch('black-forest-labs/FLUX.1-Fill-dev','7326a96224b2513681b5d97281c83af967926bb6',lambda f:f=='model_index.json' or f.startswith(('scheduler/','text_encoder/','text_encoder_2/','tokenizer/','tokenizer_2/','transformer/','vae/')))
for entry in manifest:
 if entry['file'] in ['depth_anything_v2_vitl.pth','ControlNetLama.pth'] or entry['file'].startswith('lora_hubs/'):
  link(repo/'checkpoints'/Path(entry['file']).name,Path(entry['path']))
# SAM is official upstream URL, local SHA compared to previously independently recorded artifact SHA.
p=r/'models/sam_vit_h_4b8939.pth';p.parent.mkdir(exist_ok=True)
if not p.exists():
 partial=p.with_suffix('.partial');urllib.request.urlretrieve('https://dl.fbaipublicfiles.com/segment_anything/sam_vit_h_4b8939.pth',partial);partial.rename(p)
sha=digest(p);assert sha=='a7bf3b02f3ebf1267aba913ff637d9a2d5c33d3173bb679e46d9f338c26f262e'
with zipfile.ZipFile(p) as z:assert z.testzip() is None
link(repo/'checkpoints/sam_vit_h_4b8939.pth',p)
manifest.append({'url':'https://dl.fbaipublicfiles.com/segment_anything/sam_vit_h_4b8939.pth','bytes':p.stat().st_size,'actual_sha256':sha,'reference':'previous independent artifact digest, not official full-file checksum','path':str(p)});save()
# Default model-ID loaders must resolve to these exact pins, without network drift.
refs={f['repo']:f['revision'] for f in manifest if 'repo' in f}
for rid,rev in refs.items():
 ref=r/'hf/hub'/('models--'+rid.replace('/','--'))/'refs/main'
 ref.parent.mkdir(parents=True,exist_ok=True)
 if ref.exists():assert ref.read_text().strip()==rev,(rid,'existing default ref differs')
 else:ref.write_text(rev)
(r/'pinned-cache-refs.json').write_text(json.dumps(refs,indent=2))
print('FINISHED',len(manifest),'files',len(errors),'errors',flush=True)
raise SystemExit(int(bool(errors)))
