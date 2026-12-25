import asyncio
import base64
import io
from contextlib import nullcontext

import pytest
from PIL import Image, ImageDraw

from core.workflow import agent, graph
from services.inference import photo


def payload(question="Que signifie AL-03 ?", **fields):
    return {"action": "question", "question": question, "history": False} | fields


@pytest.mark.parametrize(("fields", "equipment", "expected"), [
    ({}, {"id": "E1"}, ["search_manual"]),
    ({"photo_key": "p"}, None, ["analyze_photo", "search_manual"]),
    ({"question": "Quel est l'historique du disque ?"}, {"id": "E1"},
     ["search_manual", "get_equipment_history", "get_open_tickets"]),
    ({"question": "Quel est l'historique du disque ?"}, None, ["search_manual"]),
    ({"action": "ticket", "question": "Ticket pour une fuite"}, {"id": "E1"}, []),
])
def test_agent_chooses_only_needed_read_tools(fields, equipment, expected):
    assert agent.choose_tools(payload() | fields, equipment) == expected


@pytest.mark.parametrize(("question", "expected"), [
    ("Peut-on lancer une reconstruction du disque ?", "Que dit le manuel sur : lancer une reconstruction du disque ?"),
    ("Est-ce que le manuel remplace la notice ?", "Que dit le manuel sur : le manuel remplace la notice ?"),
    ("Que vérifie-t-on sur un HBA ?", None),
    ("Quelle est la cause du voyant orange ?", "Quelle est la cause du voyant orange (LED) ?"),
    ("Quel est le prix du SAN-LAB 2000 ?", None),
])
def test_reformulation_is_deterministic(question, expected):
    assert agent.reformulate(question) == expected


@pytest.mark.parametrize("second_status", ["answered", "insufficient_evidence"])
def test_workflow_searches_at_most_twice(monkeypatch, second_status):
    request = {
        "id": "request", "trace_id": "trace", "user_id": "tech", "history": None,
        "input": payload("Peut-on lancer une reconstruction du disque ?"),
    }
    searches, saved = [], []

    async def documentary(_request, _equipment, query=None):
        searches.append(query)
        return graph.envelope(request, second_status if query else "insufficient_evidence", "Réponse")

    monkeypatch.setattr(graph, "load_authorized_request", lambda _: (request, None))
    monkeypatch.setattr(graph, "documentary", documentary)
    monkeypatch.setattr(graph, "db", nullcontext)
    monkeypatch.setattr(graph, "audit", lambda *_: None)
    monkeypatch.setattr(graph, "remaining", lambda _: 50)
    monkeypatch.setattr(graph, "save", lambda _id, answer: saved.append(answer.status))
    asyncio.run(graph.builder.compile().ainvoke({"request_id": "request", "user_id": "tech"}))
    assert searches == [None, "Que dit le manuel sur : lancer une reconstruction du disque ?"]
    assert saved == [second_status]


def test_photo_reports_codes_and_indicator(monkeypatch):
    image = Image.new("RGB", (400, 300), "gray")
    ImageDraw.Draw(image).ellipse((180, 140, 200, 160), fill=(255, 20, 20))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    monkeypatch.setattr(photo, "read_text", lambda _: "Baie AL-03")
    result = photo.observe(base64.b64encode(buffer.getvalue()).decode())
    assert "AL-03" in result
    assert "rouge" in result and "vert" not in result


def test_coloured_cable_is_not_an_indicator():
    image = Image.new("RGB", (400, 300), "gray")
    ImageDraw.Draw(image).line((60, 150, 340, 150), fill=(255, 120, 20), width=6)
    assert photo.indicators(image) == []
