"""健康检查可靠性回归：liveness/readiness 分离 + SQLite 依赖故障映射为 503。

背景（第六轮 P4 实测问题）：
1. 数据库文件不可用时 /api/health 仍返回 200，监控与容器探针无法发现研究数据层故障；
2. SQLite 被写锁占用时，研究写入等待约 5.5s 后返回通用 500，客户端无法区分“依赖暂时忙”和“服务器 bug”。

修复：
- 新增 /api/health/ready 就绪检查（数据库可读 → 200 ready，否则 503 degraded，不泄漏路径）；
- middleware 将 SQLite locked/busy/unable-to-open 映射为 503 + Retry-After（liveness 不变）。
"""

import sqlite3

from fastapi.testclient import TestClient

from api import app


def test_readiness_ok_with_valid_database(tmp_path, monkeypatch):
    monkeypatch.setenv("ARK_RESEARCH_DB", str(tmp_path / "research.sqlite3"))
    client = TestClient(app)
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["research_db"] == "ok"
    assert payload["env"] in ("development", "production")


def test_readiness_degraded_when_database_unavailable(tmp_path, monkeypatch):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("ARK_RESEARCH_DB", str(blocker / "sub" / "research.sqlite3"))
    client = TestClient(app)
    response = client.get("/api/health/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["research_db"] == "research_db_unavailable"
    assert "not_a_dir" not in response.text
    # liveness 仍为 200（进程存活），与 readiness 区分
    assert client.get("/api/health").status_code == 200


def test_sqlite_locked_write_returns_503_with_retry_after(tmp_path, monkeypatch):
    db_path = tmp_path / "research.sqlite3"
    monkeypatch.setenv("ARK_RESEARCH_DB", str(db_path))
    client = TestClient(app)
    assert client.get("/api/health/ready").status_code == 200  # 初始化 schema

    holder = sqlite3.connect(str(db_path), timeout=2)
    holder.execute("BEGIN IMMEDIATE")
    try:
        response = client.put(
            "/api/research/consent",
            headers={"X-Anonymous-ID": "66666666-6666-4666-8666-666666666666"},
            json={"accepted": True, "version": "midterm-v1"},
        )
    finally:
        holder.rollback()
        holder.close()
    assert response.status_code == 503
    assert response.headers.get("retry-after") == "5"
    assert "服务器内部错误" not in response.text
    assert "Traceback" not in response.text
    # 锁释放后恢复正常
    ok = client.put(
        "/api/research/consent",
        headers={"X-Anonymous-ID": "66666666-6666-4666-8666-666666666666"},
        json={"accepted": True, "version": "midterm-v1"},
    )
    assert ok.status_code == 200
