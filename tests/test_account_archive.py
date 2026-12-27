from __future__ import annotations

import sqlite3
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from human_design.account_auth import current_account_id, require_account_id
from human_design.archive import EncryptedArchive
from human_design.web_api import HumanDesignWebStore, create_app
import human_design.web_api as web_api


@pytest.fixture(autouse=True)
def _disable_external_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")


def _client(path, key: str, identity: dict[str, str | None], *, raise_server_exceptions: bool = True) -> TestClient:
    app = create_app(HumanDesignWebStore(EncryptedArchive(path, key)))
    app.dependency_overrides[current_account_id] = lambda: identity["user"]

    def required() -> str:
        if identity["user"] is None:
            raise HTTPException(status_code=401, detail="请先登录。")
        return identity["user"] or ""

    app.dependency_overrides[require_account_id] = required
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def test_production_archive_configuration_fails_closed(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HD_ARCHIVE_MODE", raising=False)
    monkeypatch.delenv("HD_ARCHIVE_DB_PATH", raising=False)
    monkeypatch.delenv("HD_ARCHIVE_KEY", raising=False)
    with pytest.raises(RuntimeError, match="both HD_ARCHIVE_DB_PATH and HD_ARCHIVE_KEY"):
        create_app()

    monkeypatch.setenv("HD_ARCHIVE_KEY", Fernet.generate_key().decode())
    with pytest.raises(RuntimeError, match="both HD_ARCHIVE_DB_PATH and HD_ARCHIVE_KEY"):
        HumanDesignWebStore.from_environment()
    monkeypatch.setenv("HD_ARCHIVE_DB_PATH", "relative/archive.sqlite3")
    with pytest.raises(RuntimeError, match="absolute"):
        HumanDesignWebStore.from_environment()

    monkeypatch.setenv("HD_ARCHIVE_DB_PATH", str(Path(web_api.__file__).resolve().parents[1] / "archive.sqlite3"))
    with pytest.raises(RuntimeError, match="outside the application release"):
        HumanDesignWebStore.from_environment()

    monkeypatch.setenv("HD_ARCHIVE_DB_PATH", str(tmp_path / "archive.sqlite3"))
    assert HumanDesignWebStore.from_environment().archive is not None
    monkeypatch.setenv("HD_ARCHIVE_KEY", "invalid")
    with pytest.raises(ValueError):
        HumanDesignWebStore.from_environment()

    monkeypatch.setenv("HD_ARCHIVE_MODE", "guest-dev")
    with pytest.raises(RuntimeError, match="must not set"):
        HumanDesignWebStore.from_environment()
    monkeypatch.delenv("HD_ARCHIVE_DB_PATH")
    monkeypatch.delenv("HD_ARCHIVE_KEY")
    assert HumanDesignWebStore.from_environment().archive is None


def _create_chart(client: TestClient) -> dict:
    response = client.post("/api/charts", json={
        "user_name": "测试者", "gender": "female", "birth_date": "1988-07-12",
        "birth_time": "09:30", "timezone_name": "Asia/Shanghai",
        "city": "杭州", "region": "浙江",
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_account_archive_survives_restart_and_isolates_every_read(tmp_path) -> None:
    path = tmp_path / "outside-release" / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": "account-a"}
    client = _client(path, key, identity)
    chart = _create_chart(client)
    chart_id = chart["chart_id"]
    reading = client.post("/api/readings/main", json={"chart_id": chart_id}).json()
    detail = client.post("/api/readings/detail", json={"chart_id": chart_id, "key": "channels"}).json()
    book = client.get(f"/api/charts/{chart_id}/reading-book").json()
    report_map = client.post("/api/interpretation-maps", json={"chart_id": chart_id, "map_type": "body"}).json()
    report_response = client.post("/api/reports", json={"chart_id": chart_id, "report_type": "overview"})
    assert report_response.status_code == 200
    report = report_response.json()
    chat = client.post("/api/chat", json={"chart_id": chart_id, "question": "最近怎样安排休息？"}).json()
    assert chat["session"]["messages"]
    assert "claim_token" not in chart

    with sqlite3.connect(path) as db:
        rows = db.execute("SELECT payload FROM documents").fetchall()
    assert rows
    ciphertext = b"".join(row[0] for row in rows)
    assert "1988-07-12".encode() not in ciphertext
    assert "最近怎样安排休息".encode() not in ciphertext

    restarted = _client(path, key, identity)
    listed = restarted.get("/api/archive/charts")
    assert listed.status_code == 200
    assert [item["chart_id"] for item in listed.json()["charts"]] == [chart_id]
    assert restarted.get(f"/api/charts/{chart_id}").json()["bodygraph_svg"] == chart["bodygraph_svg"]
    assert restarted.post("/api/readings/main", json={"chart_id": chart_id}).json() == reading
    assert restarted.post("/api/readings/detail", json={"chart_id": chart_id, "key": "channels"}).json() == detail
    assert restarted.get(f"/api/charts/{chart_id}/reading-book").json() == book
    assert restarted.post("/api/interpretation-maps", json={"chart_id": chart_id, "map_type": "body"}).json() == report_map
    assert restarted.get(f"/api/archive/reports/{report['report_id']}").json() == report
    assert restarted.get(f"/api/archive/charts/{chart_id}/sessions").json()["sessions"][0]["session_id"] == chat["session_id"]

    identity["user"] = "account-b"
    assert restarted.get("/api/archive/charts").json()["charts"] == []
    assert restarted.get(f"/api/charts/{chart_id}").status_code == 404
    assert restarted.get(f"/api/charts/{chart_id}/bodygraph.svg").status_code == 404
    assert restarted.get(f"/api/archive/charts/{chart_id}/sessions").status_code == 404
    assert restarted.post("/api/readings/main", json={"chart_id": chart_id}).status_code == 404
    assert restarted.post("/api/chat", json={"chart_id": chart_id, "question": "你好"}).status_code == 404
    assert restarted.get(f"/api/archive/reports/{report['report_id']}").status_code == 404


def test_guest_content_requires_explicit_claim_and_cannot_be_reclaimed(tmp_path) -> None:
    identity = {"user": None}
    path = tmp_path / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    guest = _client(path, key, identity)
    chart = _create_chart(guest)
    chart_id = chart["chart_id"]
    token = chart["claim_token"]
    guest.post("/api/readings/main", json={"chart_id": chart_id})
    guest.post("/api/chat", json={"chart_id": chart_id, "question": "怎样做决定？"})

    identity["user"] = "account-a"
    authenticated = _client(path, key, identity)
    assert authenticated.get(f"/api/charts/{chart_id}").status_code == 404
    assert authenticated.post("/api/archive/claim", json={"chart_id": chart_id, "claim_token": "wrong"}).status_code == 404
    assert authenticated.post("/api/archive/claim", json={"chart_id": chart_id, "claim_token": token}).status_code == 200
    assert authenticated.get(f"/api/charts/{chart_id}").status_code == 200
    assert len(authenticated.get(f"/api/archive/charts/{chart_id}/sessions").json()["sessions"]) == 1
    assert authenticated.post("/api/archive/claim", json={"chart_id": chart_id, "claim_token": token}).status_code == 404
    identity["user"] = None
    assert guest.get(f"/api/charts/{chart_id}").status_code == 404


def test_older_chart_shape_can_reopen_with_original_svg(tmp_path) -> None:
    path = tmp_path / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": "account-a"}
    client = _client(path, key, identity)
    chart = _create_chart(client)
    cipher = Fernet(key.encode())
    with sqlite3.connect(path) as db:
        payload = json.loads(cipher.decrypt(db.execute(
            "SELECT payload FROM documents WHERE kind='chart' AND document_id=?", (chart["chart_id"],)
        ).fetchone()[0]))
        del payload["chart"]["variables"]
        db.execute(
            "UPDATE documents SET payload=? WHERE kind='chart' AND document_id=?",
            (cipher.encrypt(json.dumps(payload).encode()), chart["chart_id"]),
        )
    reopened = _client(path, key, identity).get(f"/api/charts/{chart['chart_id']}")
    assert reopened.status_code == 200
    assert reopened.json()["bodygraph_svg"] == chart["bodygraph_svg"]


def test_parallel_tabs_keep_both_turns_and_all_sessions_are_listed(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": "account-a"}
    first_client = _client(path, key, identity)
    chart_id = _create_chart(first_client)["chart_id"]
    seed = first_client.post("/api/chat", json={"chart_id": chart_id, "question": "先聊身体"})
    assert seed.status_code == 200
    session_id = seed.json()["session_id"]

    def delayed_answer(**kwargs):
        time.sleep(0.08)
        return f"回应：{kwargs['question']}", "local-fallback", None, False

    monkeypatch.setattr(web_api, "_generate_chat_answer", delayed_answer)
    other_client = _client(path, key, identity)
    barrier = Barrier(2)

    def send(client: TestClient, question: str):
        barrier.wait()
        return client.post("/api/chat", json={"chart_id": chart_id, "session_id": session_id, "question": question})

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(send, first_client, "来自窗口一")
        second = pool.submit(send, other_client, "来自窗口二")
        assert first.result().status_code == 200
        assert second.result().status_code == 200

    sessions = _client(path, key, identity).get(f"/api/archive/charts/{chart_id}/sessions").json()["sessions"]
    assert len(sessions) == 1
    messages = sessions[0]["messages"]
    assert len(messages) == 6
    for index in (2, 4):
        assert messages[index]["role"] == "user"
        assert messages[index + 1]["role"] == "assistant"
        assert messages[index + 1]["content"] == f"回应：{messages[index]['content']}"

    # A second conversation on the same chart remains independently recoverable.
    another = first_client.post("/api/chat", json={"chart_id": chart_id, "question": "另起一段"})
    assert another.status_code == 200
    all_sessions = _client(path, key, identity).get(f"/api/archive/charts/{chart_id}/sessions").json()["sessions"]
    assert {session["session_id"] for session in all_sessions} == {session_id, another.json()["session_id"]}


def test_interrupted_answer_leaves_user_message_in_archive(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": "account-a"}
    client = _client(path, key, identity, raise_server_exceptions=False)
    chart_id = _create_chart(client)["chart_id"]

    def interrupted(**kwargs):
        raise RuntimeError("simulated worker interruption")

    monkeypatch.setattr(web_api, "_generate_chat_answer", interrupted)
    response = client.post("/api/chat", json={"chart_id": chart_id, "question": "请保留这一句"})
    assert response.status_code == 500
    sessions = _client(path, key, identity).get(f"/api/archive/charts/{chart_id}/sessions").json()["sessions"]
    assert len(sessions) == 1
    assert [(item["role"], item["content"]) for item in sessions[0]["messages"]] == [
        ("user", "请保留这一句")
    ]


def test_identity_comes_only_from_trusted_me_response(monkeypatch: pytest.MonkeyPatch) -> None:
    request = Request({"type": "http", "headers": [
        (b"cookie", b"guichu_session=opaque"), (b"x-user-id", b"attacker"),
    ]})
    captured = {}

    class FakeClient:
        def __init__(self, **options):
            captured["options"] = options
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return None
        def get(self, url, *, headers):
            captured.update({"url": url, "headers": headers})
            return httpx.Response(200, request=httpx.Request("GET", url), json={"user": {"id": "account-a", "phone": "00000000000"}})

    monkeypatch.setattr(httpx, "Client", FakeClient)
    assert current_account_id(request) == "account-a"
    assert captured["url"].endswith("/api/auth/me")
    assert captured["headers"] == {"Cookie": "guichu_session=opaque", "Host": "guichu.chat"}
    assert captured["options"]["trust_env"] is False
    assert current_account_id(Request({"type": "http", "headers": [(b"x-user-id", b"attacker")]})) is None
