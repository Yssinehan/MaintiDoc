import asyncio
import base64
import json
from contextlib import nullcontext

import httpx
import pytest

from core.workflow import graph
from schemas.inference import Generation


@pytest.mark.parametrize("failure", ["http_503", "connection", "deadline"])
def test_transient_model_retry_uses_shared_budget(monkeypatch, failure):
    calls = []
    initial_remaining = 2.02 if failure == "deadline" else 40
    secondary_remaining = 2.01 if failure == "deadline" else 15
    timeouts = iter((initial_remaining, secondary_remaining))

    async def generate(payload, timeout):
        calls.append((payload.data, timeout, payload.alternate))
        if not payload.alternate:
            request = httpx.Request("POST", "http://inference:8002/generate")
            if failure == "http_503":
                httpx.Response(503, request=request).raise_for_status()
            if failure == "connection":
                raise httpx.ConnectError("Inference unreachable", request=request)
            await asyncio.sleep(10)
        return Generation(text=json.dumps({
            "request_id": "request", "trace_id": "trace", "status": "insufficient_evidence",
            "answer": "Capacité non précisée.", "citations": [], "uncertainties": [],
            "clarification_question": None, "proposed_action": None,
        }), revision="test-revision")

    monkeypatch.setattr(graph, "generate", generate)
    monkeypatch.setattr(graph, "remaining", lambda _: next(timeouts))
    monkeypatch.setattr(graph, "reserve", lambda request_id, kind: calls.append((request_id, kind)))
    data = {"request_id": "request", "trace_id": "trace"}
    result = asyncio.run(graph.model_call({"id": "request", "trace_id": "trace"}, "answer", data, [], []))
    assert result.status == "insufficient_evidence"
    assert calls == [
        ("request", "model"), (data, (initial_remaining - 2) / 2, False),
        ("request", "model"), (data, secondary_remaining - 2, True),
    ]


def test_documentary_verification_receives_only_cited_evidence(monkeypatch):
    request = {"id": "request", "trace_id": "trace", "user_id": "tech", "input": {
        "question": "Quel contrôleur ?", "photo_key": "photo",
    }}
    rows = [
        {"id": "text", "document_id": "san", "version": 1, "page": 2, "body": "Contrôleur A", "object_key": None},
        {"id": "figure", "document_id": "san", "version": 1, "page": 4, "body": "Figure non citée", "object_key": "image"},
    ]
    citation = {key: value for key, value in graph.prompt_proof(rows[0]).items() if key != "text"}
    answer = graph.envelope(request, "answered", "Contrôleur A [C1]", citations=[citation | {"claim_ids": ["C1"]}])
    calls = []
    downloads = []
    photo = base64.b64encode(b"photo").decode()
    figure = base64.b64encode(b"image").decode()

    async def model_call(_request, prompt, data, images, _evidence):
        calls.append((prompt, [proof["element_id"] for proof in data.get("retrieved_evidence", [])], images))
        return answer if prompt == "answer" else graph.envelope(request, "answered", "Preuve confirmée.")

    def get(key, _maximum):
        downloads.append(key)
        return key.encode()

    def retrieve(_user, _question, _equipment, encoded_photo):
        assert encoded_photo == photo
        return rows

    monkeypatch.setattr(graph, "retrieve", retrieve)
    monkeypatch.setattr(graph, "get", get)
    monkeypatch.setattr(graph, "model_call", model_call)
    monkeypatch.setattr(graph, "db", nullcontext)
    monkeypatch.setattr(graph, "authorized_request", lambda *_: (request, {"groups": ["demo"]}, None))
    monkeypatch.setattr(graph, "evidence_query", lambda _connection, ids, _groups: [rows[0]] if ids == ["text"] else [])
    assert asyncio.run(graph.documentary(request, None)) == answer
    assert downloads == ["photo", "image"]
    assert calls == [
        ("visual_analysis", [], [photo]),
        ("answer", ["text", "figure"], [photo, figure]),
        ("evidence_check", ["text"], [photo]),
    ]


@pytest.mark.parametrize("revoked", [False, True])
def test_documentary_outage_shows_only_currently_authorized_excerpts(monkeypatch, revoked):
    request = {"id": "request", "trace_id": "trace", "user_id": "tech", "input": {"question": "Que signifie AL-03 ?"}}
    row = {
        "id": "table", "document_id": "san", "version": 1, "page": 5, "object_key": None,
        "body": "AL-03 | Volume indisponible\nAL-04 | Capacité libre faible",
    }

    async def unavailable(*_args):
        raise graph.GenerationUnavailable

    monkeypatch.setattr(graph, "model_call", unavailable)
    monkeypatch.setattr(graph, "retrieve", lambda *_: [row])
    monkeypatch.setattr(graph, "remaining", lambda _: 40)
    monkeypatch.setattr(graph, "db", nullcontext)
    monkeypatch.setattr(graph, "authorized_request", lambda *_: (request, {"groups": ["demo"]}, None))
    monkeypatch.setattr(graph, "evidence_query", lambda *_: [] if revoked else [row])
    result = asyncio.run(graph.documentary(request, None))
    assert result.ticket_id is None and result.proposed_action is None
    assert "Génération indisponible" in result.answer and "AL-04" not in result.answer
    if revoked:
        assert result.status == "insufficient_evidence" and not result.citations
        assert "Volume indisponible" not in result.answer
    else:
        assert result.status == "answered" and "Volume indisponible" in result.answer
        assert result.citations[0].page == 5 and result.citations[0].claim_ids == ["C1"]
