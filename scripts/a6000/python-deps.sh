#!/bin/bash
set -euxo pipefail
trap 'rc=$?; printf "%s\n" "$rc" > /workspace/layerpano3d-a6000/python-deps.exit' EXIT
PY=/workspace/layerpano3d-a6000/venv/bin/python
$PY -m pip install -c /workspace/layerpano3d-a6000/constraints.txt -r /workspace/layerpano3d-a6000/requirements-a6000.txt
$PY -m pip install --no-deps xformers==0.0.27.post2 --index-url https://download.pytorch.org/whl/cu118
$PY -m pip install --no-deps git+https://github.com/facebookresearch/segment-anything.git@6fdee8f2727f4506cfbbe553e23b895e27956588
$PY -m pip check
