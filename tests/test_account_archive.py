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
from human_design.archive import EncryptedArchive, guest_chart_access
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
    guest.headers["X-Chart-Token"] = token
    assert guest.post("/api/readings/main", json={"chart_id": chart_id}).status_code == 200
    assert guest.post("/api/chat", json={"chart_id": chart_id, "question": "怎样做决定？"}).status_code == 200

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
    assert guest.get(f"/api/archive/charts/{chart_id}/sessions").status_code == 404
    archive = EncryptedArchive(path, key)
    with guest_chart_access(token), pytest.raises(HTTPException) as denied:
        archive.save_document("main_reading", chart_id, chart_id, None, {}, "2026-01-01")
    assert denied.value.status_code == 404
    assert archive.load_document("main_reading", chart_id, "account-a")["l2"]


def test_guest_archive_binds_all_documents_to_the_matching_chart_token(tmp_path) -> None:
    path = tmp_path / "archive.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": None}
    client = _client(path, key, identity)
    chart = _create_chart(client)
    other = _create_chart(client)
    chart_id = chart["chart_id"]
    headers = {"X-Chart-Token": chart["claim_token"]}
    report = client.post("/api/reports", headers=headers, json={"chart_id": chart_id}).json()
    chat = client.post("/api/chat", headers=headers, json={"chart_id": chart_id, "question": "如何确认时间？"}).json()
    assert chat["session"]["messages"]
    paths = [
        f"/api/charts/{chart_id}",
        f"/api/charts/{chart_id}/bodygraph.svg",
        f"/api/charts/{chart_id}/reading-book",
        f"/api/archive/charts/{chart_id}/sessions",
        f"/api/archive/charts/{chart_id}/reports",
        f"/api/archive/reports/{report['report_id']}",
    ]
    reopened = _client(path, key, identity)
    for url in paths:
        response = reopened.get(url, headers=headers)
        assert response.status_code == 200, url
        assert "no-store" in response.headers["cache-control"]
        assert "noindex" in response.headers["x-robots-tag"]
        assert chart["claim_token"] not in response.text
        assert reopened.get(url).status_code == 404
        assert reopened.get(url, headers={"X-Chart-Token": other["claim_token"]}).status_code == 404

    for url, fields in [
        ("/api/readings/main", {}),
        ("/api/readings/detail", {"key": "channels"}),
        ("/api/interpretation-maps", {"map_type": "talent"}),
        ("/api/reports", {}),
        ("/api/chat", {"question": "如何读图？"}),
        ("/api/images/reading-visual", {}),
    ]:
        payload = {"chart_id": chart_id, **fields}
        assert reopened.post(url, json=payload).status_code == 404
        assert reopened.post(url, json=payload, headers={"X-Chart-Token": "invalid"}).status_code == 404

    archive = EncryptedArchive(path, key)
    assert archive.list_documents("session", chart_id, None) == []
    with guest_chart_access(chart["claim_token"]):
        assert len(archive.list_documents("session", chart_id, None)) == 1
    assert archive.list_documents("session", chart_id, None) == []


def test_guest_dev_ignores_unrelated_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(create_app(HumanDesignWebStore()))
    client.cookies.set("unrelated", "local")

    def unexpected_auth_call(**kwargs):
        pytest.fail("guest-dev must not connect to the account service")

    monkeypatch.setattr(httpx, "Client", unexpected_auth_call)
    chart = _create_chart(client)
    assert "claim_token" not in chart
    assert client.get(f"/api/charts/{chart['chart_id']}").status_code == 200
    assert client.get("/api/archive/charts").status_code == 401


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
        payload["user_name"] = None
        del payload["chart"]["variables"]
        db.execute(
            "UPDATE documents SET payload=? WHERE kind='chart' AND document_id=?",
            (cipher.encrypt(json.dumps(payload).encode()), chart["chart_id"]),
        )
    reopened = _client(path, key, identity).get(f"/api/charts/{chart['chart_id']}")
    assert reopened.status_code == 200
    assert reopened.json()["user_name"] is None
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


def test_pre_08_splenic_chart_and_reports_reopen_without_overwriting_archive(tmp_path):
    path = tmp_path / "saved.sqlite3"
    key = Fernet.generate_key().decode()
    identity = {"user": "reader"}
    client = _client(path, key, identity)
    chart = client.post("/api/charts", json={
        "user_name": "合成样本", "birth_date": "1962-01-01", "birth_time": "00:00", "timezone_name": "UTC",
    }).json()
    chart_id = chart["chart_id"]
    archive = EncryptedArchive(path, key)
    source = archive.load_document("chart", chart_id, "reader")
    assert source["chart"]["summary"]["authority"]["code"] == "splenic"
    source["chart"]["summary"]["authority"]["code"] = "spleen"
    source["user_name"] = None
    # Simulate a stored document without the new article fields.
    old_reading = {"l1": "旧版", "l2": "原始文章"}
    old_map = {"map_type": "channels", "overview": "旧版通道"}
    for kind, doc_id, payload in (
        ("chart", chart_id, source), ("main_reading", chart_id, old_reading),
        ("map", f"{chart_id}:channels:deep", old_map),
    ):
        archive.save_document(kind, doc_id, chart_id, "reader", payload, source["created_at_utc"])
    reader = _client(path, key, identity)
    restored = reader.get(f"/api/charts/{chart_id}").json()
    assert restored["user_name"] is None and restored["bodygraph_svg"] == chart["bodygraph_svg"]
    assert restored["chart"]["summary"]["authority"]["code"] == "splenic"
    assert "spleen" in {c["code"] for c in restored["chart"]["centers"]}
    main = reader.post("/api/readings/main", json={"chart_id": chart_id}).json()
    assert "Splenic Authority" in str(main["essay"]["chapters"][1]["basis"])
    for topic in ("body", "talent", "channels", "wealth", "mission", "relationship"):
        result = reader.post("/api/interpretation-maps", json={"chart_id": chart_id, "map_type": topic}).json()
        assert result["essay"]["chapters"]
        assert result["overview"] == result["essay"]["lead"]
    assert archive.load_document("chart", chart_id, "reader") == source
    assert archive.load_document("main_reading", chart_id, "reader") == old_reading
    assert archive.load_document("map", f"{chart_id}:channels:deep", "reader") == old_map
