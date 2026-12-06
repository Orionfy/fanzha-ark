#!/usr/bin/env bash
# 《反诈方舟》后端启动脚本（Linux 无 systemd 环境的备用方式；生产推荐 deploy/systemd/fanzha-ark.service）
# 用法：
#   ENV_FILE=/etc/fanzha-ark/env ./deploy/start_server.sh
# 说明：
#   - 默认从 /etc/fanzha-ark/env 读取环境变量（不存在则使用默认值）；
#   - 只监听 127.0.0.1:${PORT:-8000}，由 nginx/平台加密并反代；
#   - 需要已创建虚拟环境并安装 requirements（见 deploy/README.md）。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="$REPO_ROOT/theater-module/anti-fraud-game"
ENV_FILE="${ENV_FILE:-/etc/fanzha-ark/env}"
VENV="${VENV:-$REPO_ROOT/.venv}"

if [ -f "$ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

APP_ENV="${APP_ENV:-production}"
PORT="${PORT:-8000}"
DATA_DIR="${ARK_DATA_DIR:-/var/lib/fanzha-ark/data}"

mkdir -p "$DATA_DIR"
: "${ARK_RESEARCH_DB:=$DATA_DIR/research.sqlite3}"
export APP_ENV PORT ARK_RESEARCH_DB
export TRUST_PROXY_HEADERS="${TRUST_PROXY_HEADERS:-1}"

UVICORN="$VENV/bin/uvicorn"
if [ ! -x "$UVICORN" ]; then
  echo "未找到 uvicorn：$UVICORN" >&2
  echo "请先创建虚拟环境：python3 -m venv $VENV && $VENV/bin/pip install -r $APP_DIR/requirements.txt" >&2
  exit 2
fi

cd "$APP_DIR"
echo "[start] APP_ENV=$APP_ENV PORT=$PORT ARK_RESEARCH_DB=$ARK_RESEARCH_DB"
exec "$UVICORN" api:app --host 127.0.0.1 --port "$PORT" \
  --proxy-headers --forwarded-allow-ips=127.0.0.1
