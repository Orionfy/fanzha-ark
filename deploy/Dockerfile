# 后端容器镜像（B 组）——支持持久化 SQLite 数据卷
# 构建（仓库根目录）：
#   docker build -f deploy/Dockerfile -t fanzha-ark-api .
# 运行（数据卷必须挂载，否则重启后研究数据丢失）：
#   docker run -d -p 127.0.0.1:8000:8000 -v fanzha-data:/data \
#     -e CORS_ORIGINS=https://orionfy.github.io fanzha-ark-api
# 或使用 deploy/docker-compose.yml。
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PORT=8000 \
    ARK_RESEARCH_DB=/data/research.sqlite3 \
    ARK_RESEARCH_MODE=development

WORKDIR /app

COPY theater-module/anti-fraud-game/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY theater-module/anti-fraud-game/ ./

# 持久化目录 + 非 root 运行
RUN mkdir -p /data \
    && addgroup --system app \
    && adduser --system --ingroup app --home /app app \
    && chown -R app:app /app /data
ARG ARK_BUILD_REVISION
ENV ARK_BUILD_REVISION=$ARK_BUILD_REVISION
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

# 容器/平台前面通常还有一层反代（HTTPS 终止），因此信任转发头 + 生产模式
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
