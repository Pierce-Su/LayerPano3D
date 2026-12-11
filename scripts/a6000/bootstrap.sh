#!/bin/bash
set -euxo pipefail
export UV_PYTHON_INSTALL_DIR=/workspace/layerpano3d-a6000/python
uv python install 3.10
uv venv --python 3.10 --seed /workspace/layerpano3d-a6000/venv
/workspace/layerpano3d-a6000/venv/bin/python -m pip install torch==2.4.0 torchvision==0.19.0 --index-url https://download.pytorch.org/whl/cu118
