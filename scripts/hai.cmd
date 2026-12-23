@echo off
setlocal
cd /d "%~dp0.."
set "AI_BACKEND=hai"
set "HF_HUB_OFFLINE=1"
set "TOKENIZERS_PARALLELISM=false"
set "PYTHONUNBUFFERED=1"
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_INDEX_URL=https://mirrors.cloud.tencent.com/pypi/simple"
if defined HAI_PIP_INDEX set "PIP_INDEX_URL=%HAI_PIP_INDEX%"
if not defined HAI_PYTHON set "HAI_PYTHON=python"
set "PY=.venv-hai\Scripts\python.exe"
if /i "%~1"=="inspect" goto inspect
if /i "%~1"=="prepare" goto prepare
if /i "%~1"=="evaluate" goto evaluate
if /i "%~1"=="download" goto launch
if /i "%~1"=="check" goto launch
if /i "%~1"=="demo" goto launch
if /i "%~1"=="web" goto launch
echo Usage: scripts\hai.cmd inspect / prepare / download / check / demo / web / evaluate
exit /b 2
:inspect
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
"%HAI_PYTHON%" -V
"%HAI_PYTHON%" -c "import torch; print('PyTorch',torch.__version__,'CUDA',torch.cuda.is_available())"
exit /b %errorlevel%
:prepare
"%HAI_PYTHON%" -c "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ required'" || exit /b 1
if not exist "%PY%" "%HAI_PYTHON%" -m venv --system-site-packages .venv-hai
if not exist "%PY%" exit /b 1
"%PY%" -m pip install --prefer-binary -r requirements-hai.txt || exit /b 1
"%PY%" -m unittest discover -s tests -q || exit /b 1
"%PY%" -m scripts.hai_runtime check
exit /b %errorlevel%
:evaluate
"%PY%" -m scripts.train_match_head || exit /b 1
"%PY%" -m scripts.evaluate_cases || exit /b 1
"%PY%" -m scripts.benchmark_api
exit /b %errorlevel%
:launch
if not exist "%PY%" (
 echo Run scripts\hai.cmd prepare first.
 exit /b 1
)
"%PY%" -m scripts.hai_runtime %~1
exit /b %errorlevel%
