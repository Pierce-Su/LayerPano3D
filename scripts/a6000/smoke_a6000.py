import sys,os,json,time,subprocess,traceback,importlib
from pathlib import Path
import numpy as np
import torch
R=Path('/workspace/layerpano3d-a6000')
def finite(x):assert torch.isfinite(x).all()
def gpu():
 busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
 assert not busy,'GPU busy: '+busy
 print(torch.__version__,torch.version.cuda,torch.cuda.get_device_name(),torch.cuda.get_device_capability(),flush=True)
 for dtype in [torch.float32,torch.float16,torch.bfloat16]:
  a=torch.randn(128,128,device='cuda',dtype=dtype);finite(a@a)
def knn():
 import simple_knn._C as m
 print('KNN module',m.__file__)
 torch.manual_seed(16806);p=torch.randn(128,3,device='cuda');got=m.distCUDA2(p)
 ref=torch.cdist(p,p).square();ref.fill_diagonal_(float('inf'));ref=ref.topk(3,largest=False).values.mean(1)
 err=(got-ref).abs().max().item();assert torch.allclose(got,ref,atol=2e-5,rtol=2e-5);print('KNN error',err)
def raster():
 import diff_gaussian_rasterization as m
 print('RASTER',m.__file__,m._C.__file__)
 from utils.graphics import getProjectionMatrix
 settings=m.GaussianRasterizationSettings(32,32,1.,1.,torch.zeros(3,device='cuda'),1.,torch.eye(4,device='cuda'),getProjectionMatrix(0.01,100,1.57079632679,1.57079632679).T.cuda(),0,torch.zeros(3,device='cuda'),False,False)
 means=torch.tensor([[0.,0.,2.],[.2,.1,3.]],device='cuda',requires_grad=True)
 screen=torch.zeros_like(means,requires_grad=True);color=torch.tensor([[1.,.2,.3],[.1,.8,.2]],device='cuda',requires_grad=True)
 opacity=torch.full((2,1),.8,device='cuda',requires_grad=True);scale=torch.full((2,3),.15,device='cuda',requires_grad=True)
 rotation=torch.tensor([[1.,0.,0.,0.],[1.,0.,0.,0.]],device='cuda',requires_grad=True)
 out=m.GaussianRasterizer(settings)(means,screen,opacity,colors_precomp=color,scales=scale,rotations=rotation)
 assert len(out)==4
 rgb,radii,depth,alpha=out
 for x in [rgb,depth,alpha]:finite(x)
 assert (radii>0).all() and alpha.max()>0
 loss=rgb.sum()+depth.sum()*.01+alpha.sum()*.1;loss.backward()
 for x in [means,screen,color,opacity,scale,rotation]:assert x.grad is not None;finite(x.grad)
 assert color.grad.abs().sum()>0 and means.grad.abs().sum()>0
 print('RASTER four shapes',[list(x.shape) for x in out],'loss',loss.item())
def attention():
 import pasd.myutils.vaehook as h
 from diffusers.models.attention_processor import Attention
 for dtype in [torch.float32,torch.float16,torch.bfloat16]:
  a=Attention(query_dim=64,heads=1,dim_head=64,norm_num_groups=32).to(device='cuda',dtype=dtype)
  x=torch.randn(1,64,8,8,device='cuda',dtype=dtype,requires_grad=True)
  for fun in [h.attn_forward_new_xformers,h.attn_forward_new_pt2_0]:
   a.zero_grad();x.grad=None;y=fun(a,x);finite(y);y.float().square().mean().backward();finite(x.grad);assert x.grad.abs().sum()>0
   print('PASD ATTENTION',dtype,fun.__name__,float(y.float().abs().mean()))
  queue=[];h.attn2task(queue,a); y=queue[2][1](x);finite(y)
 # Prove unavailable-xformers dispatch now reaches the native SDPA branch.
 old=h.is_xformers_available;h.is_xformers_available=lambda:False
 try:
  queue=[];h.attn2task(queue,a);finite(queue[2][1](x))
 finally:h.is_xformers_available=old
 print('PASD fallback routing passed')
def solver():
 from instaOmniDepth import depthmapAlign as m
 from instaOmniDepth.EigenSolvers import LinearSolver
 from scipy import sparse
 print('DEPTH module',m.__file__)
 x=np.arange(12,dtype=np.float64).reshape(3,4);assert np.array_equal(m.python_numpy_mat_test(x),x)
 a=sparse.csc_matrix([[4.,1.],[1.,3.]]);b=np.array([1.,2.]);s=LinearSolver(a,LinearSolver.solverType.SimplicialLDLT);z=s.solve(b);assert np.allclose(a@z,b)
 h,w=12,16;y,x=np.mgrid[:h,:w];d1=np.full((h,w),2.,dtype=np.float64);d2=d1+1.
 corr=np.column_stack([y[1:-1,1:-1].ravel(),x[1:-1,1:-1].ravel(),y[1:-1,1:-1].ravel(),x[1:-1,1:-1].ravel()]).astype(np.float64)
 m.init('group');assert m.ceres_solver_option(2,100,20,-1)>=0
 try:
  folder=R/'solver-fixture';folder.mkdir(exist_ok=True)
  out,coeff=m.depthmap_stitch(str(folder),[1.,40.,.007],[d1,d2],[0,1],1,{0:{1:corr},1:{0:corr}},2,2,True,True,[np.ones((2,2)),np.ones((2,2))],[np.zeros((2,2)),np.zeros((2,2))],False)
  before=float(np.abs(d1-d2).mean());after=float(np.abs(out[0]-out[1]).mean())
  assert all(np.isfinite(t).all() for t in out+coeff);assert after<before*.5,(before,after)
  print('CERES MAE',before,after)
 finally:m.shutdown()
 from utility import blending
 assert blending.LinearSolver is LinearSolver
 print('utility.blending actual import passed')
def imports():
 for name in ['diffusers','transformers','peft','open_clip','timm','segment_anything','utils.lama','utils.depth_alignment','src.pipeline_flux_fill','src.Infusion.depth_inpainting.inference.depth_inpainting_pipeline_half','pasd.models.pasd.unet_2d_condition','pasd.models.pasd.controlnet','pasd.pipelines.pipeline_pasd','LayerPano','gaussian_renderer']:
  m=importlib.import_module(name);print('IMPORT',name,getattr(m,'__file__',None))
if __name__=='__main__':
 name=sys.argv[1];t=time.monotonic()
 try:
  globals()[name]();torch.cuda.synchronize() if torch.cuda.is_initialized() else None
  print('PASS',name,'seconds',time.monotonic()-t,'max_vram_bytes',torch.cuda.max_memory_allocated() if torch.cuda.is_initialized() else 0,flush=True)
 except Exception:traceback.print_exc();sys.exit(1)
