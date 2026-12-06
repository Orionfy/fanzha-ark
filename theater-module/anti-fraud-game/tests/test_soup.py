"""反诈海龟汤 API 回归测试（TestClient，补齐 B2 模块覆盖）。"""

from fastapi.testclient import TestClient

from api import app
from soup.puzzles import PUZZLES

client = TestClient(app)


def _start(puzzle_id: str = "1") -> dict:
    response = client.post("/api/soup/start", json={"puzzle_id": puzzle_id})
    assert response.status_code == 200
    return response.json()


def test_puzzle_list_has_six_puzzles_without_spoilers() -> None:
    response = client.get("/api/soup/puzzles")

    assert response.status_code == 200
    puzzles = response.json()["puzzles"]
    assert len(puzzles) == 6
    for puzzle in puzzles:
        assert set(puzzle) == {
            "id", "name", "description", "icon", "theme", "tags", "difficulty",
            "cover", "fraud_type", "total_clues", "tips",
        }
        # 列表接口不得泄露汤底与线索答案
        assert "soup_bottom" not in puzzle
        assert "clues" not in puzzle


def test_start_returns_surface_and_zero_progress() -> None:
    state = _start("1")

    assert state["puzzle_id"] == "1"
    assert state["soup_surface"]
    assert state["revealed_count"] == 0
    assert state["total_clues"] == len(PUZZLES["1"]["clues"])
    assert state["is_over"] is False
    client.delete(f"/api/soup/{state['session_id']}")


def test_ask_matching_clue_reveals_progress() -> None:
    state = _start("1")
    session_id = state["session_id"]
    keyword = PUZZLES["1"]["clues"][0]["keywords"][0]

    response = client.post(f"/api/soup/{session_id}/ask", json={"text": f"是不是和「{keyword}」有关？"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] in ("yes", "no")
    assert body["clue"] is not None
    assert body["revealed_count"] == 1
    client.delete(f"/api/soup/{session_id}")


def test_irrelevant_and_repeated_questions() -> None:
    state = _start("2")
    session_id = state["session_id"]
    first = client.post(f"/api/soup/{session_id}/ask", json={"text": "今天天气怎么样"}).json()
    repeated = client.post(f"/api/soup/{session_id}/ask", json={"text": "今天天气怎么样呀"}).json()

    assert first["answer"] == "irrelevant"
    assert repeated["answer"] == "repeat"
    client.delete(f"/api/soup/{session_id}")


def test_hints_increment_then_exhaust() -> None:
    state = _start("3")
    session_id = state["session_id"]
    used = []
    for _ in range(3):
        used.append(client.post(f"/api/soup/{session_id}/hint").json()["hints_used"])
    exhausted = client.post(f"/api/soup/{session_id}/hint").json()

    assert used == [1, 2, 3]
    assert exhausted["exhausted"] is True
    assert exhausted["remaining"] == 0
    client.delete(f"/api/soup/{session_id}")


def test_reveal_returns_rating_and_cleans_up() -> None:
    state = _start("4")
    session_id = state["session_id"]

    revealed = client.post(f"/api/soup/{session_id}/reveal")

    assert revealed.status_code == 200
    body = revealed.json()
    result = body["result"]
    assert body["is_over"] is True
    assert result["rating"] in ("S", "A", "B", "C", "D")
    assert result["soup_bottom"]
    assert len(result["lessons"]) == 3
    assert client.post(f"/api/soup/{session_id}/ask", json={"text": "还能问吗"}).status_code == 400
    assert client.delete(f"/api/soup/{session_id}").status_code == 200
    assert client.post(f"/api/soup/{session_id}/hint").status_code == 404


def test_unknown_puzzle_returns_400() -> None:
    assert client.post("/api/soup/start", json={"puzzle_id": "999"}).status_code == 400
