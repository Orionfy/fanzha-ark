"""B4 安全加固回归测试（TestClient，不依赖外部服务）。

覆盖：
- CORS 来源白名单（GitHub Pages 放行 / 未知来源拒绝）
- 请求体大小上限 413
- 422 校验错误不回显原始输入、孤立代理项不再 500
- 知识库答题列表长度上限
- 健康检查、安全响应头、请求 ID
"""

from fastapi.testclient import TestClient

from api import app

client = TestClient(app)


def test_health_returns_ok_and_version() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "fanzha-ark-api"
    assert isinstance(body["sessions"], dict)


def test_security_headers_and_request_id_present() -> None:
    response = client.get("/api/scenarios")

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert len(response.headers["X-Request-ID"]) == 36


def test_cors_allows_project_site_origin() -> None:
    response = client.get("/api/scenarios", headers={"Origin": "https://orionfy.github.io"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://orionfy.github.io"


def test_cors_rejects_unknown_origin() -> None:
    response = client.get("/api/scenarios", headers={"Origin": "https://evil.example.com"})

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_cors_preflight_allows_localhost_dev_port() -> None:
    response = client.options(
        "/api/battle/scenarios",
        headers={
            "Origin": "http://127.0.0.1:5500",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code in (200, 204)
    assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:5500"


def test_oversized_body_rejected_with_413() -> None:
    response = client.post(
        "/api/battle/start",
        content=b"x" * (70 * 1024),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413


def test_validation_error_does_not_echo_input_or_internal_fields() -> None:
    long_text = "啊" * 501

    response = client.post("/api/battle/any-id/reply", json={"text": long_text})

    assert response.status_code == 422
    assert long_text not in response.text
    assert '"input"' not in response.text
    assert '"ctx"' not in response.text


def test_lone_surrogate_text_is_rejected_instead_of_500() -> None:
    # 孤立代理项 \ud800 在 JSON 字符串中合法，但 UTF-8 编码会失败；必须返回 422 而不是 500
    payload = b'{"name":"\\ud800","gender":"1","identity":"2","scenario_id":"1"}'

    response = client.post("/api/game/start", content=payload, headers={"Content-Type": "application/json"})

    assert response.status_code == 422


def test_knowledge_answers_list_has_upper_bound() -> None:
    answers = [{"qid": "q-not-exist", "choice": 0} for _ in range(100)]

    response = client.post("/api/knowledge/quiz/submit", json={"answers": answers})

    assert response.status_code == 422


def test_invalid_json_body_returns_422_not_500() -> None:
    response = client.post(
        "/api/game/start",
        content=b"{not-json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422


def test_debug_games_endpoint_enabled_in_development() -> None:
    # 默认 development 环境保留调试接口；production 下该路由不注册（见 docs/DEPLOYMENT.md）
    response = client.get("/api/games")

    assert response.status_code == 200
    assert "games" in response.json()
