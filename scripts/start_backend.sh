#!/usr/bin/env bash
# 启动《反诈方舟》后端 API（Linux/macOS）
# 用法：bash scripts/start_backend.sh [port]
set -euo pipefail

PORT="${1:-8000}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/theater-module/anti-fraud-game"
PY="$APP/.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "[start] 未找到虚拟环境，先创建：python3 -m venv $APP/.venv && $APP/.venv/bin/pip install -r $APP/requirements.txt" >&2
  exit 1
fi

export APP_ENV="${APP_ENV:-development}"
echo "[start] APP_ENV=$APP_ENV listen=0.0.0.0:$PORT"
cd "$APP"
exec "$PY" -m uvicorn api:app --host 0.0.0.0 --port "$PORT"
