# Linux（WSL2 Ubuntu）运行与部署验证记录

- 时间：2026-12-07 02:10（UTC+8）
- 环境：WSL2 Ubuntu，Python 3.14.4，独立 venv（/tmp/rc1linux-venv），从 requirements.txt 全新安装
- 安装结果：fastapi 0.165.2 / uvicorn 0.55.0 / pydantic 2.14.4（均在 requirements 范围内）
- 启动：APP_ENV=production ARK_RESEARCH_DB=/tmp/rc1-linux-data/research.sqlite3 uvicorn api:app --host 127.0.0.1 --port 8040
- 验证：/api/health 200；/api/scenarios 200（9 条）；/api/research/notice 200；deploy/verify_deployment.sh PASS=10 FAIL=0
- 结论：后端代码与依赖可在 Linux 正常运行，无 Windows 专属依赖（未用 Windows API；路径基于 pathlib；数据库用环境变量/绝对路径）
- 限制：WSL2 与 Windows 同属一台物理机，不等于独立服务器/跨机器验证；未在真实云服务器/学校服务器运行
