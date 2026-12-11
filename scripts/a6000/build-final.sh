#!/bin/bash
set -euxo pipefail
trap 'rc=$?; printf "%s\n" "$rc" > /workspace/layerpano3d-a6000/build-final.exit' EXIT
source /workspace/layerpano3d-a6000/env.sh
cd /workspace/LayerPano3D
python -c 'import torch,numpy; print(torch.__version__,torch.version.cuda,numpy.__version__)'
$CUDA_HOME/bin/nvcc --version
python -m pip install --no-build-isolation --no-deps -v ./submodules/diff-gaussian-rasterization ./submodules/simple-knn
cmake -S submodules/360monodepth/code/cpp -B /workspace/layerpano3d-a6000/build360 -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=$LAYERPANO_NATIVE_PREFIX -DCMAKE_C_COMPILER=$CC -DCMAKE_CXX_COMPILER=$CXX -DPython3_EXECUTABLE=/workspace/layerpano3d-a6000/venv/bin/python -DPYTHON_EXECUTABLE=/workspace/layerpano3d-a6000/venv/bin/python -Dpybind11_DIR=$LAYERPANO_NATIVE_PREFIX/share/cmake/pybind11
cmake --build /workspace/layerpano3d-a6000/build360 --target depth_stitch EigenSolvers -j4
cd submodules/360monodepth/code/cpp/python
python -m pip install --no-build-isolation --no-deps -v .
python -m pip check
