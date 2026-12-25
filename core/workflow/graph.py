import asyncio
import base64
import re
from typing import TypedDict

from httpx import HTTPStatusError, TransportError
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.types.json import Jsonb

from core.ingestion.objects import MAX_IMAGE, get
from core.retrieval.search import evidence_query, retrieve
from core.security.approvals import create_draft, load_draft, token_for
from core.security.database import audit, db
from core.security.identity import Denied
from core.workflow.agent import SECOND_SEARCH_SECONDS, choose_tools, reformulate
from core.workflow.risk import blocked_operation
from core.workflow.state import (
    BudgetExceeded,
    authorized_request,
    envelope,
    fail,
    pause,
    remaining,
    reserve,
    save,
)
from schemas.inference import GenerateInput
from schemas.maintenance import DraftInput, History, OpenTickets, TicketCreated
from schemas.response import ResponseEnvelope
from services.inference.client import generate
from services.mcp_maintenance.client import ToolRefused, call

DOCUMENT_REFERENCE = re.compile(r"\b[a-z]{2,}(?:-[a-z0-9]+)*-[0-9]+\b")


class GraphState(TypedDict, total=False):
    request_id: str
    user_id: str
    query: str
    next: str


class GenerationUnavailable(RuntimeError):
    pass


def load_authorized_request(state: GraphState) -> tuple[dict, dict | None]:
    with db() as connection:
        request, _, equipment = authorized_request(connection, state["request_id"], state["user_id"])
    return request, equipment


def evidence_reference(row: dict) -> dict:
    return {
        "document_id": str(row["document_id"]), "document_version": str(row["version"]),
        "page": row["page"], "element_id": str(row["id"]),
    }


def prompt_proof(row: dict) -> dict:
    return evidence_reference(row) | {"text": row["body"][:1100]}


def validate_output(text: str, request: dict, evidence: list[dict]) -> ResponseEnvelope:
    response = ResponseEnvelope.model_validate_json(text)
    if (
        response.request_id != str(request["id"]) or response.trace_id != str(request["trace_id"])
        or response.status not in {"answered", "needs_clarification", "insufficient_evidence"}
        or response.ticket_id or response.proposed_action
    ):
        raise ValueError("L’enveloppe générée ne correspond pas à la demande.")
    actual = {row["element_id"]: row for row in evidence}
    for citation in response.citations:
        proof = actual.get(citation.element_id)
        if not proof or (
            citation.document_id, citation.document_version, citation.page
        ) != (proof["document_id"], proof["document_version"], proof["page"]):
            raise ValueError("Citation hors des preuves disponibles.")
    if response.status == "answered" and evidence:
        mentioned = set(re.findall(r"\[(C[1-9][0-9]*)\]", response.answer))
        cited = {claim for citation in response.citations for claim in citation.claim_ids}
        if not cited or cited != mentioned:
            raise ValueError("Correspondance affirmations et citations manquante.")
    return response


async def model_call(request: dict, prompt: str, data: dict, images: list[str], evidence: list[dict]):
    request_id = str(request["id"])
    alternate = False
    for attempt in range(2):
        # Leave time to recheck evidence and persist the documentary fallback.
        available = remaining(request_id) - 2
        if available <= 0:
            raise GenerationUnavailable
        timeout = available if attempt else available / 2
        reserve(request_id, "model")
        try:
            async with asyncio.timeout(timeout):
                result = await generate(
                    GenerateInput(prompt=prompt, data=data, images=images, alternate=alternate), timeout,
                )
        except (HTTPStatusError, TransportError, TimeoutError) as exc:
            if isinstance(exc, HTTPStatusError) and exc.response.status_code != 503:
                raise
            if attempt:
                raise GenerationUnavailable from exc
            alternate = True
            continue
        try:
            return validate_output(result.text, request, evidence)
        except ValueError:
            if attempt:
                raise
            data = {**data, "format_correction_required": True}
    raise AssertionError("Unreachable")


def documentary_excerpts(request: dict, rows: list[dict]) -> ResponseEnvelope:
    request_id = str(request["id"])
    remaining(request_id)
    with db() as connection:
        _, user, _ = authorized_request(connection, request_id, request["user_id"])
        current = {
            str(row["id"]): row for row in evidence_query(
                connection, [str(row["id"]) for row in rows], user["groups"],
            )
        }
    references = set(DOCUMENT_REFERENCE.findall(request["input"]["question"].lower()))
    lines = []
    citations = []
    for row in rows:
        source = current.get(str(row["id"]))
        if not source or not source["body"].strip():
            continue
        text = source["body"].strip()
        if references:
            text = "\n".join(
                line for line in text.splitlines()
                if references.intersection(DOCUMENT_REFERENCE.findall(line.lower()))
            )
            if not text:
                continue
        claim = f"C{len(citations) + 1}"
        citations.append(evidence_reference(source) | {"claim_ids": [claim]})
        lines.append(f"[{claim}] « {text[:700]} »")
        if len(citations) == 2:
            break
    intro = (
        "Analyse de la photo ou génération indisponible."
        if request["input"].get("photo_key") else "Génération indisponible."
    )
    if not lines:
        return envelope(request, "insufficient_evidence", intro + " Aucun extrait pertinent disponible.")
    answer = intro + " Extraits du manuel à consulter.\n\n" + "\n\n".join(lines)
    return envelope(request, "answered", answer, citations=citations)


async def documentary(request: dict, equipment: dict | None, query: str | None = None) -> ResponseEnvelope:
    request_id = str(request["id"])
    payload = request["input"]
    question = query or payload["question"]
    key = payload.get("photo_key")
    data = {
        "request_id": request_id, "trace_id": str(request["trace_id"]),
        "user_input": question, "equipment_context": equipment,
    }
    observed = ""
    photo = base64.b64encode(await asyncio.to_thread(get, key, MAX_IMAGE)).decode() if key else None
    photos = [photo] if photo else []
    visual_unavailable = False
    if photos and not payload.get("clarified"):
        try:
            visual = await model_call(request, "visual_analysis", data, photos, [])
        except GenerationUnavailable:
            visual_unavailable = True
        else:
            if visual.status == "needs_clarification":
                return visual
            observed = data["visual_observations"] = visual.answer
            # A code read on the photo identifies the manual entry when the question has none.
            codes = DOCUMENT_REFERENCE.findall(observed.lower())
            alarms = [code.upper() for code in dict.fromkeys(codes) if code.startswith("al-")]
            if alarms and not DOCUMENT_REFERENCE.search(question.lower()):
                question = data["user_input"] = f"Que signifie {alarms[0]} ?"
    rows = await asyncio.to_thread(retrieve, request["user_id"], question, equipment, photo)
    if visual_unavailable:
        photos = []
    if not rows:
        return envelope(request, "insufficient_evidence", "Aucune preuve documentaire autorisée.")
    proofs = [prompt_proof(row) for row in rows]
    figures = {
        str(row["id"]): base64.b64encode(await asyncio.to_thread(get, row["object_key"], MAX_IMAGE)).decode()
        for row in rows if row["object_key"]
    }
    data.update(
        retrieved_evidence=proofs, marker_instruction=(
            "Marque chaque affirmation documentée par [C1], [C2], etc., et utilise les mêmes "
            "identifiants sans crochets dans claim_ids. Cite chaque affirmation factuelle."
        ),
    )
    try:
        answer = await model_call(request, "answer", data, (photos + list(figures.values()))[:4], proofs)
    except GenerationUnavailable:
        return documentary_excerpts(request, rows)
    if answer.status == "insufficient_evidence" and not answer.citations:
        return envelope(request, "insufficient_evidence", "Les preuves disponibles ne précisent pas l’information demandée.")
    if answer.status != "answered":
        return answer
    cited_ids = {citation.element_id for citation in answer.citations}
    verification_data = {
        **data,
        "retrieved_evidence": [proof for proof in proofs if proof["element_id"] in cited_ids],
        "claims_to_check": {
            "answer": answer.answer,
            "citations": [citation.model_dump() for citation in answer.citations],
        },
        "marker_instruction": (
            "Retourne answered avec citations=[] uniquement si toutes les affirmations "
            "sont soutenues. Sinon retourne insufficient_evidence."
        ),
    }
    cited_images = [image for element_id, image in figures.items() if element_id in cited_ids]
    try:
        verification = await model_call(
            request, "evidence_check", verification_data, (photos + cited_images)[:4], [],
        )
    except GenerationUnavailable:
        return documentary_excerpts(request, rows)
    with db() as connection:
        _, user, _ = authorized_request(connection, request_id, request["user_id"])
        current = evidence_query(connection, list(cited_ids), user["groups"])
    if verification.status != "answered" or len(current) != len(cited_ids):
        return envelope(request, "insufficient_evidence", "Le soutien des affirmations est insuffisant.")
    if visual_unavailable:
        answer.uncertainties.append("La photo n’a pas été analysée. La réponse vient uniquement du manuel.")
    elif observed:
        answer.uncertainties.append(f"Lecture automatique de la photo, à confirmer sur place : {observed}.")
    if query:
        answer.uncertainties.append("Réponse obtenue après une seconde recherche reformulée.")
    return answer


async def second_search(request: dict, equipment: dict | None, query: str) -> ResponseEnvelope:
    try:
        return await documentary(request, equipment, query)
    except (BudgetExceeded, GenerationUnavailable):
        return envelope(
            request, "insufficient_evidence", "Les preuves disponibles ne précisent pas l’information demandée.",
        )


async def fetch_history(request: dict, equipment_id: str) -> None:
    history = History.model_validate(await call(
        request, "get_equipment_history", {"equipment_id": equipment_id},
    ))
    tickets = OpenTickets.model_validate(await call(
        request, "get_open_tickets", {"equipment_id": equipment_id},
    ))
    with db() as connection:
        connection.execute("UPDATE requests SET history=%s WHERE id=%s", (
            Jsonb({"interventions": history.model_dump()["items"], "tickets": tickets.model_dump()["items"]}),
            request["id"],
        ))


async def process_request(state: GraphState) -> dict:
    request, equipment = load_authorized_request(state)
    request_id = str(request["id"])
    payload = request["input"]
    action = payload["action"]
    if action == "question" and (category := blocked_operation(payload["question"])):
        with db() as connection:
            audit(connection, "risk_gate", category, request["user_id"], request_id)
        save(request_id, envelope(
            request, "insufficient_evidence",
            "Action refusée. MaintiDoc ne pilote aucun équipement. Préparez un ticket pour un technicien habilité.",
        ))
        return {"next": "end"}
    query = state.get("query")
    if not query:
        tools = choose_tools(payload, equipment)
        with db() as connection:
            audit(connection, "agent_plan", ",".join(tools) or action, request["user_id"], request_id)
        if equipment and not request["history"] and "get_equipment_history" in tools:
            await fetch_history(request, equipment["id"])
    if action == "history":
        answer = (
            envelope(request, "completed", "Historique de maintenance disponible.")
            if equipment else envelope(
                request, "needs_clarification",
                clarification_question="Quel équipement souhaitez-vous consulter ?",
            )
        )
    elif action == "ticket" and equipment:
        with db() as connection:
            user_request, user, _ = authorized_request(connection, request_id, request["user_id"])
            if user["role"] not in {"technician", "manager"}:
                raise Denied()
            content = DraftInput(
                title=f"Demande de maintenance — {equipment['id']}",
                description=payload["question"],
            )
            draft = create_draft(connection, str(user_request["id"]), equipment["id"], content)
        answer = envelope(request, "pending_approval", "Brouillon à relire.", proposed_action=draft)
        pause(request_id, answer)
        return {"next": "approval"}
    elif action == "ticket":
        answer = envelope(request, "needs_clarification", clarification_question="Quel équipement est concerné ?")
    elif query:
        answer = await second_search(request, equipment, query)
    else:
        answer = await documentary(request, equipment)
        if (
            answer.status == "insufficient_evidence" and reformulate(payload["question"])
            and remaining(request_id) > SECOND_SEARCH_SECONDS
        ):
            return {"next": "reformulate"}
    if answer.status == "needs_clarification":
        pause(request_id, answer)
    else:
        save(request_id, answer)
    return {"next": "end", "query": ""}


def prepare_second_search(state: GraphState) -> dict:
    """Second and last search: the stored query prevents another loop."""
    request, _ = load_authorized_request(state)
    with db() as connection:
        audit(connection, "agent_plan", "second_search", request["user_id"], str(request["id"]))
    return {"query": reformulate(request["input"]["question"])}


def await_approval(_state: GraphState) -> dict:
    return {"next": interrupt({"status": "pending_approval"})}


def confirmed_ticket(connection, approval_id, idempotency_key) -> dict | None:
    return connection.execute(
        "SELECT id FROM tickets WHERE approval_id=%s AND idempotency_key=%s",
        (approval_id, idempotency_key),
    ).fetchone()


async def create_ticket(state: GraphState) -> dict:
    request, _ = load_authorized_request(state)
    request_id = str(request["id"])
    with db() as connection:
        draft = load_draft(connection, request_id)
        approval = connection.execute(
            """SELECT id FROM approvals WHERE draft_id=%s AND draft_hash=%s AND user_id=%s
               AND NOT revoked AND (consumed IS NOT NULL OR expires>clock_timestamp())""",
            (draft["id"], draft["hash"], request["user_id"]),
        ).fetchone()
        stored = confirmed_ticket(connection, approval["id"], draft["idempotency_key"]) if approval else None
    if stored:
        ticket_id = stored["id"]
    elif approval:
        try:
            result = await call(
                request, "create_ticket",
                {key: draft[key] for key in ("equipment_id", "title", "description")}
                | {"approval_token": token_for(approval["id"])},
                idempotency_key=str(draft["idempotency_key"]),
            )
            ticket_id = TicketCreated.model_validate(result).ticket_id
        except ToolRefused:
            save(request_id, fail(request, "ticket_refused", "La création du ticket a été refusée."))
            return {}
        except Exception:  # noqa: BLE001 - the ticket may already have been committed.
            with db() as connection:
                confirmed = confirmed_ticket(connection, approval["id"], draft["idempotency_key"])
            if not confirmed:
                save(request_id, fail(
                    request, "ticket_unconfirmed", "Le résultat de la création reste à confirmer.", True,
                ), "creating")
                return {}
            ticket_id = confirmed["id"]
    else:
        save(request_id, fail(request, "approval_required", "Une approbation valide est requise."))
        return {}
    load_authorized_request(state)
    save(request_id, envelope(request, "completed", "Ticket confirmé.", ticket_id=ticket_id))
    return {}


def reject(state: GraphState) -> dict:
    request, _ = load_authorized_request(state)
    save(str(request["id"]), envelope(request, "completed", "Brouillon refusé."))
    return {}


builder = StateGraph(GraphState)
builder.add_node("compose", process_request)
builder.add_node("reformulate", prepare_second_search)
builder.add_node("await_approval", await_approval)
builder.add_node("create_ticket", create_ticket)
builder.add_node("reject", reject)
builder.add_edge(START, "compose")
builder.add_conditional_edges("compose", lambda state: state["next"], {
    "approval": "await_approval", "reformulate": "reformulate", "end": END,
})
builder.add_edge("reformulate", "compose")
builder.add_conditional_edges("await_approval", lambda state: state["next"], {"approve": "create_ticket", "reject": "reject"})
builder.add_edge("create_ticket", END)
builder.add_edge("reject", END)


async def run(checkpointer: AsyncPostgresSaver, state: GraphState, decision: str | None = None):
    request, _ = load_authorized_request(state)
    request_id = str(request["id"])
    config = {"configurable": {"thread_id": request_id}, "recursion_limit": 12}
    graph = builder.compile(checkpointer=checkpointer)
    try:
        invocation = Command(resume=decision) if decision else state
        if decision == "reject":
            await graph.ainvoke(invocation, config)
        else:
            async with asyncio.timeout(remaining(request_id)):
                await graph.ainvoke(invocation, config)
    except Denied:
        raise
    except Exception as exc:  # noqa: BLE001 - persist the outcome of a failed workflow.
        with db() as connection:
            current, _, _ = authorized_request(connection, request_id, state["user_id"])
            audit(connection, "workflow", type(exc).__name__, state["user_id"], request_id)
        if current["state"] == "creating":
            answer = fail(request, "ticket_unconfirmed", "Le résultat de la création reste à confirmer.", True)
            save(request_id, answer, "creating")
        else:
            exhausted = isinstance(exc, (BudgetExceeded, TimeoutError))
            answer = fail(
                request, "budget_exhausted" if exhausted else "service_unavailable",
                "Limite de traitement atteinte." if exhausted else "Un service requis est indisponible.",
                not exhausted,
            )
            save(request_id, answer)
