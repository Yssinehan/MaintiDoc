import json
from urllib.parse import parse_qs

import httpx

from scripts.telegram_client import TelegramClient

ACTOR = 42
REQUEST_ID = "19a20bdf-d701-4b24-aa74-67b4cc372efc"


def client(telegram, api):
    return TelegramClient(
        httpx.Client(base_url="https://api.telegram.org/bot123:example/", transport=httpx.MockTransport(telegram)),
        httpx.Client(base_url="https://api:8000", transport=httpx.MockTransport(api)),
        ACTOR, "demo", "fixture",
    )


def update(text, *, kind="private", chat_id=ACTOR, sender=ACTOR):
    return {"chat": {"type": kind, "id": chat_id}, "from": {"id": sender}, "text": text}


def envelope(status, **overrides):
    return httpx.Response(200, json={
        "request_id": REQUEST_ID, "trace_id": "test", "status": status,
        "answer": "", "citations": [], "uncertainties": [],
        "clarification_question": None, "proposed_action": None, **overrides,
    })


def unreachable(request):
    raise AssertionError(f"Unexpected HTTP call to {request.url.host}.")


def test_ignores_non_private_or_unmapped_chats_and_never_submits_an_approval():
    bot = client(unreachable, unreachable)
    assert bot.reply(update("Question", kind="group")) is None
    assert bot.reply(update("Question", chat_id=43)) is None
    assert bot.reply(update("Question", sender=43)) is None
    assert "interface web MaintiDoc" in bot.reply(update("/approuver"))


def test_history_uses_technician_session_and_refreshes_expired_credentials():
    paths = []

    def api(request):
        paths.append(request.url.path)
        if request.url.path == "/api/session":
            assert json.loads(request.content)["user_id"] == "demo"
            return httpx.Response(200, json={
                "access_token": f"session-{len(paths)}", "role": "technician",
            })
        if request.url.path == "/api/requests":
            assert parse_qs(request.content.decode())["equipment_id"] == ["DEMO-P01"]
            if request.headers["authorization"] == "Bearer session-1":
                return httpx.Response(401)
            return envelope("completed", answer="Historique disponible.")
        assert request.url.path == f"/api/requests/{REQUEST_ID}/history"
        assert request.headers["authorization"] == "Bearer session-3"
        return httpx.Response(200, json={
            "interventions": [{"date": "2026-01-01", "status": "close", "description": "Inspection"}],
            "tickets": [{"ticket_id": "D-1", "status": "open", "title": "Contrôle"}],
        })

    assert "Inspection" in client(unreachable, api).reply(update("/historique DEMO-P01"))
    assert paths.count("/api/session") == 2


def test_photo_and_clarification_use_fixed_telegram_host_and_same_request():
    def telegram(request):
        assert request.url.host == "api.telegram.org"
        if request.method == "POST":
            assert request.url.path == "/bot123:example/getFile"
            assert json.loads(request.content) == {"file_id": "photo-id"}
            return httpx.Response(200, json={"ok": True, "result": {"file_path": "photos/test.jpg"}})
        assert request.url.path == "/file/bot123:example/photos/test.jpg"
        return httpx.Response(200, content=b"mock photo bytes")

    def api(request):
        if request.url.path == "/api/session":
            return httpx.Response(200, json={"access_token": "session", "role": "technician"})
        if request.url.path == "/api/requests":
            assert "multipart/form-data" in request.headers["content-type"]
            assert b"mock photo bytes" in request.content
            return envelope("needs_clarification", clarification_question="Quel équipement ?")
        assert request.url.path == f"/api/requests/{REQUEST_ID}/clarify"
        assert json.loads(request.content) == {"answer": "C’est la pompe."}
        return envelope("answered", answer="Réponse révisée.")

    bot = client(telegram, api)
    message = update("")
    message["photo"] = [{"file_id": "photo-id", "height": 50, "width": 30}]
    assert f"/preciser {REQUEST_ID}" in bot.reply(message)
    assert bot.reply(update(f"/preciser {REQUEST_ID} C’est la pompe.")) == "Réponse révisée."
