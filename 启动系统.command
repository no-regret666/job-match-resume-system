#!/bin/zsh
set -e
cd "${0:A:h}"
if ! curl -fsS --max-time 2 http://127.0.0.1:8010/api/health >/dev/null 2>&1; then
  if [[ ! -x .venv/bin/python ]]; then
    echo "需要 Python 3.12。请参照 README.md 完成首次安装。"
    exit 1
  fi
  (for retry in {1..30}; do
     if curl -fsS http://127.0.0.1:8010/api/health >/dev/null 2>&1; then
       open http://127.0.0.1:8010/
       exit
     fi
     sleep 0.4
   done) &
  exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-proxy-headers --no-access-log
else
  open http://127.0.0.1:8010/
fi
