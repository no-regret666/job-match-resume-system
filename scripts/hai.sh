#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
export AI_BACKEND=hai
export HF_HUB_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONNOUSERSITE=1
export PYTHONUNBUFFERED=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_INDEX_URL="${HAI_PIP_INDEX:-https://mirrors.cloud.tencent.com/pypi/simple}"
umask 077
py=.venv-hai/bin/python
base="${HAI_PYTHON:-python3}"
case "${1:-help}" in
  inspect)
    "$base" -V
    df -h .
    if command -v nvidia-smi >/dev/null; then
      nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
    fi
    "$base" -c 'import torch; print("PyTorch", torch.__version__, "CUDA", torch.cuda.is_available())' || echo '当前 Python 没有可用的 PyTorch，请检查课程环境。'
    exit 0 ;;
  prepare)
    "$base" -c 'import sys; assert sys.version_info >= (3,10), "需要 Python 3.10+"'
    if [ ! -x "$py" ]; then "$base" -m venv --system-site-packages .venv-hai; fi
    "$py" -m pip install --prefer-binary -r requirements-hai.txt
    "$py" -m unittest discover -s tests -q
    exec "$py" -m scripts.hai_runtime check ;;
  download|check|demo|web|evaluate)
    if [ ! -x "$py" ]; then echo '请先执行 bash scripts/hai.sh prepare'; exit 1; fi
    if [ "$1" = evaluate ]; then
      "$py" -m scripts.train_match_head
      "$py" -m scripts.evaluate_cases
      exec "$py" -m scripts.benchmark_api
    fi
    exec "$py" -m scripts.hai_runtime "$1" ;;
  *)
    echo '用法  bash scripts/hai.sh inspect | prepare | download | check | demo | web | evaluate'
    echo '仅 download 会下载权重，demo 先运行一次虚构样例推理，再启动仅回环可见的服务。' ;;
esac
