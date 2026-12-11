import json,os,hashlib,subprocess
from pathlib import Path
from huggingface_hub import hf_hub_download
from transformers import AutoProcessor,CLIPTokenizer,T5TokenizerFast
from diffusers import DiffusionPipeline
R=Path('/workspace/layerpano3d-a6000');d=json.loads((R/'weights-manifest.json').read_text());assert not d['errors']
files=d['files'];assert len(files)==len({(f.get('repo'),f.get('file',f.get('url'))) for f in files})
for f in files:
 if 'repo' in f:
  p=Path(hf_hub_download(f['repo'],f['file'],local_files_only=True));assert p.resolve()==Path(f['path']).resolve(),f['file']
 else:assert Path(f['path']).stat().st_size==f['bytes']
# Validate every downloaded shard index points to downloaded, verified payloads.
indexes=[]
for f in files:
 if f.get('file','').endswith('.index.json'):
  p=Path(f['path']);index=json.loads(p.read_text());shards=set(index['weight_map'].values())
  for shard in shards:assert (p.parent/shard).is_file(),shard
  indexes.append({'repo':f['repo'],'index':f['file'],'shards':sorted(shards)})
for rid in ['shi-labs/oneformer_coco_swin_large','llava-hf/llava-1.5-7b-hf']:
 p=AutoProcessor.from_pretrained(rid,local_files_only=True);print('OFFLINE_PROCESSOR',rid,type(p).__name__)
flux=R/'hf/hub/models--black-forest-labs--FLUX.1-Fill-dev/snapshots/7326a96224b2513681b5d97281c83af967926bb6'
DiffusionPipeline.load_config(flux)
for cls,sub in [(CLIPTokenizer,'tokenizer'),(T5TokenizerFast,'tokenizer_2')]:
 t=cls.from_pretrained(flux/sub,local_files_only=True);assert len(t('bounded fixture').input_ids)>1;print('OFFLINE_FLUX_TOKENIZER',sub)
import open_clip
p=open_clip.get_pretrained_cfg('coca_ViT-L-14','mscoco_finetuned_laion2B-s13B-b90k')['hf_hub'].rstrip('/')
assert hf_hub_download(p,'open_clip_pytorch_model.bin',local_files_only=True)
summary={'files':len(files),'bytes':sum(f['bytes'] for f in files),'repos':len({f['repo'] for f in files if 'repo' in f}),'all_default_ref_paths_match_pins':True,'indexes':indexes,'manifest_sha256':hashlib.sha256((R/'weights-manifest.json').read_bytes()).hexdigest()}
(R/'weights-readiness.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
