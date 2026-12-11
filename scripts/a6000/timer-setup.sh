#!/bin/bash
set -euxo pipefail
trap 'rc=$?; printf "%s\n" "$rc" > /workspace/layerpano3d-a6000/timer-setup.exit' EXIT
export MAMBA_ROOT_PREFIX=/workspace/layerpano3d-a6000/mamba
/workspace/layerpano3d-a6000/micromamba install -y -p /workspace/layerpano3d-a6000/native -c conda-forge time=1.9
/workspace/layerpano3d-a6000/native/bin/time -v /workspace/layerpano3d-a6000/venv/bin/python -c 'print("TIMER_FIXTURE_OK")'
