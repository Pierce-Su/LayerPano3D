import argparse,importlib.util,json,time,gc,subprocess
from pathlib import Path
import numpy as np
import torch
from PIL import Image
from accelerate import Accelerator
R=Path('/workspace/layerpano3d-a6000');t=time.monotonic()
assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU busy'
spec=importlib.util.spec_from_file_location('native_pasd_runner','/workspace/LayerPano3D/pasd/run_layers_pasd.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
a=argparse.Namespace(use_pasd_light=False,control_type='realisr',pretrained_model_path='checkpoints/pasd/stable-diffusion-v1-5',pasd_model_path='checkpoints/pasd/checkpoint-100000',use_personalized_model=False,personalized_model_path=None,use_lcm_lora=False,encoder_tiled_size=1024,decoder_tiled_size=224,latent_tiled_size=320,latent_tiled_overlap=8,num_inference_steps=1,added_noise_level=900,init_latent_with_noise=False,offset_noise_scale=0.0)
pipe=m.load_pasd_pipeline(a,Accelerator(mixed_precision='fp16'),True)
with torch.inference_mode():
 tokens=pipe.tokenizer('bounded environment fixture',return_tensors='pt').input_ids.cuda();text=pipe.text_encoder(tokens)[0];assert torch.isfinite(text).all()
 image=Image.fromarray(np.tile(np.arange(128,dtype=np.uint8)[None,:,None],(128,1,3)))
 result=pipe(a,'bounded environment fixture',image,num_inference_steps=1,guidance_scale=9.,negative_prompt='',generator=torch.Generator('cuda').manual_seed(16806),conditioning_scale=1.).images[0]
 arr=np.asarray(result);assert result.size==(128,128) and np.isfinite(arr).all()
 result.save(R/'pasd-bounded-fixture.png')
print('PASD_NATIVE_MODEL_FIXTURE_OK',result.size,'range',int(arr.min()),int(arr.max()),'peak_bytes',torch.cuda.max_memory_allocated(),'seconds',time.monotonic()-t,flush=True)
del pipe;gc.collect();torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats()
import open_clip
from huggingface_hub import hf_hub_download
p=hf_hub_download('laion/mscoco_finetuned_CoCa-ViT-L-14-laion2B-s13B-b90k','open_clip_pytorch_model.bin',revision='f895105fb18cf5ea3ba7a1172966e4cc0ad8d743',local_files_only=True)
model,_,transform=open_clip.create_model_and_transforms('coca_ViT-L-14',pretrained=p);model=model.cuda().eval()
with torch.no_grad(),torch.autocast('cuda'):
 token=model.generate(transform(image).unsqueeze(0).cuda(),seq_len=8)
print('COCA_GPU_DECODE_OK',open_clip.decode(token[0]),'peak_bytes',torch.cuda.max_memory_allocated(),flush=True)
(R/'pasd-fixture-result.json').write_text(json.dumps({'PASD_native_loader':True,'PASD_one_step_synthetic_128px':True,'CoCa_gpu_decode':True,'full_SR_panorama':False,'seconds':time.monotonic()-t},indent=2))
