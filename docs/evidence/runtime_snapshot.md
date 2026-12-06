# 部署运行状态快照（B 组）

- 采集时间：2026-12-06T12:29:47+08:00

## 公网健康检查

- 地址：https://searches-alleged-stay-zshops.trycloudflare.com/api/health

```json
{
  "status": "ok",
  "service": "fanzha-ark-api",
  "version": "1.0.0",
  "env": "production",
  "uptime_seconds": 1481,
  "sessions": {
    "theater": 4,
    "battle": 4,
    "soup": 4
  }
}
```

## 本机端口监听

```text
127.0.0.1:8000 PID=3716 python
127.0.0.1:5500 PID=37348 python
```

## 关键进程与启动命令

```text
PID=23352 cloudflared.exe: "C:\Users\12839\Desktop\dachuang\tools\cloudflared.exe" tunnel --url http://127.0.0.1:8000 --no-autoupdate
PID=14312 python.exe: "C:\Users\12839\Desktop\dachuang\fanzha-ark\theater-module\anti-fraud-game\.venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=*
PID=3716 python.exe: "C:\Users\12839\AppData\Local\Programs\Python\Python310\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=*
PID=39336 python.exe: "C:\Users\12839\Desktop\dachuang\fanzha-ark\theater-module\anti-fraud-game\.venv\Scripts\python.exe" -m http.server 5500 --bind 127.0.0.1
PID=37348 python.exe: "C:\Users\12839\AppData\Local\Programs\Python\Python310\python.exe" -m http.server 5500 --bind 127.0.0.1
PID=35156 python.exe: "C:\Users\12839\Desktop\dachuang\fanzha-ark\theater-module\anti-fraud-game\.venv\Scripts\python.exe" runtime\make_snapshot.py
PID=12156 python.exe: "C:\Users\12839\AppData\Local\Programs\Python\Python310\python.exe" runtime\make_snapshot.py
```

## 隧道地址记录

- runtime/public_url.txt: `https://searches-alleged-stay-zshops.trycloudflare.com`

## Git 状态

```text
HEAD: 146ea47 docs: 新增 B 组验收文档并更新 README
status: M docs/B_GROUP_ACCEPTANCE.md
 M docs/DEPLOYMENT.md
 M docs/TEST_REPORT.md
?? docs/evidence/pages_live_verification.json
?? docs/evidence/pages_live_verification.md
?? docs/evidence/runtime_snapshot.md
?? docs/screenshots/pages_live_battle.png
?? docs/screenshots/pages_live_knowledge.png
?? docs/screenshots/pages_live_soup.png
?? docs/screenshots/pages_live_theater.png
?? scripts/verify_pages_live.py

146ea4737f7285ee83ef58a658a18d74a1d3b01d	refs/heads/b-group/backend-deploy
146ea4737f7285ee83ef58a658a18d74a1d3b01d	refs/heads/main
```

## 说明

- 后端启动方式：`python -m uvicorn api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips="*"`，
  环境变量 `APP_ENV=production`、`TRUST_PROXY_HEADERS=1`、`CORS_ORIGINS=https://orionfy.github.io,http://localhost:5500,http://127.0.0.1:5500`。
- 隧道进程独立于后端：后端重启期间公网地址仍存在，恢复后 `/api/health` 自动恢复 200。
- 完整启动/重启/恢复步骤见 [docs/DEPLOYMENT.md](../DEPLOYMENT.md)。
