# 《反诈方舟》后端容器镜像（B组）
# 构建（在仓库根目录执行）：
#   docker build -f deploy/Dockerfile -t fanzha-ark-api .
# 运行：
#   docker run -p 8000:8000 -e CORS_ORIGINS=https://orionfy.github.io fanzha-ark-api
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PORT=8000

WORKDIR /app

COPY theater-module/anti-fraud-game/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY theater-module/anti-fraud-game/ ./

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

# 容器/平台通常在前面再有一层反代（HTTPS 终止），故信任转发头 + 生产模式
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
