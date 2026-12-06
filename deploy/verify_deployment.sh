#!/usr/bin/env bash
# 《反诈方舟》部署后验证脚本（Linux/macOS，需 curl + python3）
# 用法：./deploy/verify_deployment.sh https://api.example.com [前端来源]
# 检查：健康检查、四模块接口数量、生产模式关闭调试接口、CORS 放行/拒绝、研究接口。
# 退出码：0=全部通过；1=存在失败。
set -u
BASE="${1:-}"
ORIGIN="${2:-https://orionfy.github.io}"
if [ -z "$BASE" ]; then
  echo "用法：$0 https://api.example.com [前端来源]"
  exit 2
fi
BASE="${BASE%/}"
PASS=0
FAIL=0

pass() { echo "[PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "[FAIL] $1"; FAIL=$((FAIL + 1)); }

check_api() {
  local path="$1" key="$2" expected="$3"
  local body
  body="$(curl -fsS --max-time 20 "$BASE$path" 2>/dev/null)" || { fail "$path 请求失败"; return; }
  if printf '%s' "$body" | python3 -c "
import json,sys
data=json.load(sys.stdin)
items=data.get('$key', data.get('$key'.replace('scenarios','scenarios')))
expected=int($expected)
count=len(items)
sys.exit(0 if count==expected else 1)
" 2>/dev/null; then
    pass "$path 返回 $expected 条"
  else
    fail "$path 数量不符（期望 $expected）"
  fi
}

echo "========== 反诈方舟部署验证：$BASE =========="
body="$(curl -fsS --max-time 20 "$BASE/api/health" 2>/dev/null)" || { fail "/api/health 无响应"; }
if printf '%s' "$body" | python3 -c "import json,sys;d=json.load(sys.stdin);sys.exit(0 if d.get('status')=='ok' else 1)" 2>/dev/null; then
  pass "/api/health status=ok"
else
  fail "/api/health 状态异常：$body"
fi

check_api "/api/scenarios" "scenarios" 9
check_api "/api/battle/scenarios" "scenarios" 5
check_api "/api/soup/puzzles" "puzzles" 6
check_api "/api/knowledge/topics" "topics" 10

# 生产模式应关闭调试接口
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$BASE/docs")"
[ "$code" = "404" ] && pass "/docs 已关闭（404）" || fail "/docs 未关闭（HTTP $code）"
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$BASE/api/games")"
[ "$code" = "404" ] && pass "/api/games 已关闭（404）" || fail "/api/games 未关闭（HTTP $code）"

# CORS：放行页面来源、拒绝未知来源
acao="$(curl -s -D - -o /dev/null --max-time 20 -H "Origin: $ORIGIN" "$BASE/api/health" | tr -d '\r' | awk -F': ' 'tolower($1)=="access-control-allow-origin"{print $2}')"
[ "$acao" = "$ORIGIN" ] && pass "CORS 放行 $ORIGIN" || fail "CORS 未放行 $ORIGIN（实际：$acao）"
acao_evil="$(curl -s -D - -o /dev/null --max-time 20 -H "Origin: https://evil.example" "$BASE/api/health" | tr -d '\r' | awk -F': ' 'tolower($1)=="access-control-allow-origin"{print $2}')"
[ -z "$acao_evil" ] && pass "CORS 拒绝未知来源" || fail "CORS 意外放行未知来源：$acao_evil"

# 研究接口（可选）：存在时应返回 200
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$BASE/api/research/notice")"
if [ "$code" = "200" ]; then
  pass "/api/research/notice 可用（dataset/version 正常）"
else
  fail "/api/research/notice 异常（HTTP $code）"
fi

echo "=============================================="
echo "结果：PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ] || exit 1
exit 0
