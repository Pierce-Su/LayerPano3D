#!/bin/bash
set -euxo pipefail
trap 'rc=$?; printf "%s\n" "$rc" > /workspace/layerpano3d-a6000/cudart-fix.exit' EXIT
export MAMBA_ROOT_PREFIX=/workspace/layerpano3d-a6000/mamba
/workspace/layerpano3d-a6000/micromamba install -y -p /workspace/layerpano3d-a6000/native -c nvidia/label/cuda-11.8.0 -c conda-forge cuda-cudart=11.8
