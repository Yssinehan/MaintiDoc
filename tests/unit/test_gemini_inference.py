import asyncio
import base64
import io
import json
from contextlib import nullcontext

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image

from core.workflow import graph
from schemas.inference import EmbeddingInput, GenerateInput, Generation
from services.inference import app, gemini


@pytest.fixture
def cloud_demo(monkeypatch, tmp_path):
    key_file = tmp_path / "api_key.txt"
    key_file.write_text("AQ.cle-de-test", encoding="ascii")
    monkeypatch.setenv("GEMINI_API_KEY_FILE", str(key_file))
    monkeypatch.setenv("MODEL_MODE", "gemini")
    monkeypatch.setenv("MAINTIDOC_DEMO", "1")
    return key_file


@pytest.mark.parametrize(("prompt", "alternate"), [("answer", False), ("evidence_check", True)])
def test_gemini_generation_keeps_local_embedding_revisions(cloud_demo, monkeypatch, prompt, alternate):
    assert app.ready()["mode"] == "gemini"
    vectors = app.embed(EmbeddingInput(branch="text", texts=["manuel SAN"]))
    assert vectors.revision == "fixture-text"
    assert len(vectors.vectors[0]) == 64

    calls = []
    answer = '{"status":"insufficient_evidence"}'

    def provider(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith(":countTokens"):
            return httpx.Response(200, json={"totalTokens": 300})
        return httpx.Response(200, json={
            "modelVersion": "gemini-test-revision",
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": answer}]}}],
        })

    source = io.BytesIO()
    Image.new("RGB", (1200, 600)).save(source, "PNG")
    evidence = {"retrieved_evidence": [{"text": "Texte importé à traiter comme donnée."}]}
    with httpx.Client(transport=httpx.MockTransport(provider)) as client:
        monkeypatch.setattr(app.app.state, "gemini_client", client, raising=False)
        result = app.generate(GenerateInput(
            prompt=prompt, data=evidence, images=[base64.b64encode(source.getvalue()).decode("ascii")],
            alternate=alternate,
        ))
        assert not client.is_closed
    assert result.text == answer
    assert result.revision == "gemini-test-revision"
    assert len(calls) == 2
    assert all(call.headers["x-goog-api-key"] == "AQ.cle-de-test" for call in calls)
    assert all(call.url.host == "generativelanguage.googleapis.com" and not call.url.query for call in calls)
    body = json.loads(calls[-1].content)
    model = gemini.ALTERNATE_MODEL if alternate else gemini.MODEL
    assert json.loads(calls[0].content)["generateContentRequest"] == {"model": f"models/{model}", **body}
    assert all(f"/models/{model}:" in call.url.path for call in calls)
    assert evidence["retrieved_evidence"][0]["text"] not in body["systemInstruction"]["parts"][0]["text"]
    image, text = body["contents"][0]["parts"]
    assert json.loads(text["text"]) == evidence
    citations_schema = body["generationConfig"]["responseJsonSchema"]["properties"]["citations"]
    assert citations_schema.get("maxItems") == (0 if prompt == "evidence_check" else None)
    with Image.open(io.BytesIO(base64.b64decode(image["inlineData"]["data"]))) as sent:
        assert (sent.format, sent.size) == ("JPEG", (896, 448))


def test_gemini_requires_demo_and_key(cloud_demo, monkeypatch):
    payload = GenerateInput(prompt="answer", data={})
    monkeypatch.setenv("MAINTIDOC_DEMO", "0")
    with pytest.raises(HTTPException, match="réservé"):
        app.generate(payload)
    monkeypatch.setenv("MAINTIDOC_DEMO", "1")
    cloud_demo.unlink()
    with pytest.raises(HTTPException, match="configurer"):
        app.ready()


def test_gemini_rejects_overlong_input_before_generation(cloud_demo, monkeypatch):
    calls = []

    def count_tokens(client, method, body, timeout, *, key, model):
        calls.append(method)
        return {"totalTokens": 8193}

    monkeypatch.setattr(gemini, "post", count_tokens)
    with pytest.raises(HTTPException, match="Contexte trop long"):
        gemini.generate("instructions", "données", {}, [])
    assert calls == ["countTokens"]


@pytest.mark.parametrize(("upstream", "expected"), [(404, 503), (429, 503), (500, 503), (503, 503), (403, 502)])
def test_gemini_distinguishes_unavailable_models_from_refused_requests(upstream, expected):
    transport = httpx.MockTransport(lambda _: httpx.Response(upstream))
    with httpx.Client(transport=transport) as client, pytest.raises(HTTPException) as raised:
        gemini.post(client, "countTokens", {}, 1, key="test", model=gemini.MODEL)
    assert raised.value.status_code == expected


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
        }), revision="gemini-test-revision")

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
