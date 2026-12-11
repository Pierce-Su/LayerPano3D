import os,time,json,resource
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
import torch
from src.pipeline_flux_fill import FluxFillPipeline
R=Path('/workspace/layerpano3d-a6000');t=time.monotonic()
pipe=FluxFillPipeline.from_pretrained('black-forest-labs/FLUX.1-Fill-dev',torch_dtype=torch.bfloat16,local_files_only=True)
pipe.load_lora_weights('/workspace/LayerPano3D/checkpoints',weight_name='pano_lora_720*1440_v1.safetensors')
assert pipe.transformer.config.in_channels==384
assert next(pipe.transformer.parameters()).dtype==torch.bfloat16
result={'native_FluxFillPipeline_cpu_load':True,'panorama_lora_load':True,'diffusion_generation':False,'transformer_in_channels':pipe.transformer.config.in_channels,'seconds':time.monotonic()-t,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'device':str(next(pipe.transformer.parameters()).device)}
(R/'flux-loader-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)
