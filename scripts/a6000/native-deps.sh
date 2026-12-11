#!/bin/bash
set -euxo pipefail
trap 'rc=$?; printf "%s\n" "$rc" > /workspace/layerpano3d-a6000/native-deps.exit' EXIT
export MAMBA_ROOT_PREFIX=/workspace/layerpano3d-a6000/mamba
/workspace/layerpano3d-a6000/micromamba create -y -p /workspace/layerpano3d-a6000/native -c nvidia/label/cuda-11.8.0 -c conda-forge python=3.10 ceres-solver=2.1 eigen=3.4 libopencv=4.8 boost-cpp=1.78 gtest pybind11=2.13 cmake=3.31 make ninja gcc_linux-64=11 gxx_linux-64=11 cuda-nvcc=11.8 cuda-cudart-dev=11.8 cuda-cccl=11.8
