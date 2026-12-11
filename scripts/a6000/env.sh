# Isolated LayerPano3D environment; source from bash.
export LAYERPANO_NATIVE_PREFIX=/workspace/layerpano3d-a6000/native
export CUDA_HOME=$LAYERPANO_NATIVE_PREFIX
export PATH=/workspace/layerpano3d-a6000/venv/bin:$LAYERPANO_NATIVE_PREFIX/bin:$PATH
export LD_LIBRARY_PATH=$LAYERPANO_NATIVE_PREFIX/lib:${LD_LIBRARY_PATH:-}
export CC=$LAYERPANO_NATIVE_PREFIX/bin/x86_64-conda-linux-gnu-cc
export CXX=$LAYERPANO_NATIVE_PREFIX/bin/x86_64-conda-linux-gnu-c++
export CUDAHOSTCXX=$CXX
export TORCH_CUDA_ARCH_LIST=8.6
export MAX_JOBS=4
export HF_HOME=/workspace/layerpano3d-a6000/hf
export TORCH_HOME=/workspace/layerpano3d-a6000/torch
export MPLCONFIGDIR=/workspace/layerpano3d-a6000/matplotlib
export PYTHONPATH=/workspace/LayerPano3D/submodules/360monodepth/code/python/src:/workspace/LayerPano3D/pasd:/workspace/LayerPano3D
export OMP_NUM_THREADS=8
export PYTHONDONTWRITEBYTECODE=1
