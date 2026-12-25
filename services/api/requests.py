import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from psycopg.types.json import Jsonb
from pydantic import Field

from core.ingestion.extract import clean_image, page_image
from core.ingestion.objects import MAX_IMAGE, MAX_PDF, get, put, remove
from core.retrieval.search import evidence_query
from core.security.approvals import approve, draft_hash, load_draft, public_draft
from core.security.database import audit, db
from core.security.identity import Denied, equipment_access
from core.workflow.graph import create_ticket, run
from core.workflow.state import activate, authorized_request, envelope, exclusive
from schemas.maintenance import Decision, DraftInput, EquipmentId
from schemas.response import ContractModel, ResponseEnvelope
from services.api.session import User

router = APIRouter()


class Clarification(ContractModel):
    answer: str = Field(min_length=1, max_length=1600)
    equipment_id: EquipmentId | None = None


class Feedback(ContractModel):
    helpful: bool
    comment: str = Field(default="", max_length=500)


class EditDraft(DraftInput):
    draft_version: int = Field(ge=1)


def result_response(connection, row: dict, user: dict) -> ResponseEnvelope:
    if row["response"] is None:
        raise HTTPException(503, "Traitement interrompu. Reprenez la demande.")
    response = ResponseEnvelope.model_validate(row["response"])
    ids = {citation.element_id for citation in response.citations}
    if ids and len(evidence_query(connection, list(ids), user["groups"])) != len(ids):
        return envelope(row, "insufficient_evidence", "Les preuves ne sont plus accessibles.")
    return response


def get_result(request_id: str, user_id: str) -> ResponseEnvelope:
    with db() as connection:
        row, user, _ = authorized_request(connection, request_id, user_id)
        return result_response(connection, row, user)


def graph_state(request_id: str, user: dict) -> dict:
    return {"request_id": request_id, "user_id": user["id"]}


@router.post("/api/requests", response_model=ResponseEnvelope)
async def submit(
    request: Request,
    user: User,
    question: Annotated[str, Form(min_length=1, max_length=2400)],
    action: Annotated[Literal["question", "history", "ticket"], Form()] = "question",
    equipment_id: Annotated[EquipmentId | None, Form()] = None,
    history: Annotated[bool, Form()] = False,
    photo: Annotated[UploadFile | None, File()] = None,
) -> ResponseEnvelope:
    if not question.strip():
        raise HTTPException(422, "La demande est vide.")
    request_id = str(uuid.uuid4())
    key = None
    with db() as connection:
        if equipment_id:
            equipment_access(connection, user, equipment_id)
    if photo:
        raw = await photo.read(MAX_IMAGE + 1)
        if len(raw) > MAX_IMAGE:
            raise HTTPException(413, "La photo dépasse 10 Mo.")
        try:
            normalized = clean_image(raw)
        except (OSError, ValueError):
            raise HTTPException(422, "Image illisible ou hors limites.") from None
        key = "uploads/" + uuid.uuid4().hex
        put(key, normalized, "image/jpeg")
    try:
        with db() as connection:
            connection.execute(
                "INSERT INTO requests (id,trace_id,user_id,equipment_id,input) VALUES (%s,%s,%s,%s,%s)",
                (request_id, uuid.uuid4(), user["id"], equipment_id, Jsonb({
                    "question": question, "action": action, "history": history, "photo_key": key,
                })),
            )
    except Exception:
        if key:
            remove(key)
        raise
    async with exclusive(request_id):
        await run(request.app.state.checkpointer, graph_state(request_id, user))
    return get_result(request_id, user["id"])


@router.get("/api/requests/{request_id}", response_model=ResponseEnvelope)
def get_request(request_id: uuid.UUID, user: User) -> ResponseEnvelope:
    return get_result(str(request_id), user["id"])


@router.get("/api/requests/{request_id}/history")
def get_history(request_id: uuid.UUID, user: User) -> dict:
    with db() as connection:
        row, _, _ = authorized_request(connection, str(request_id), user["id"])
        return row["history"] or {"interventions": [], "tickets": []}


@router.put("/api/requests/{request_id}/feedback")
def rate_answer(request_id: uuid.UUID, payload: Feedback, user: User) -> dict:
    with db() as connection:
        row, _, _ = authorized_request(connection, str(request_id), user["id"])
        if row["response"] is None:
            raise HTTPException(409, "La réponse n’est pas encore disponible.")
        connection.execute(
            """INSERT INTO feedback (request_id,user_id,helpful,comment) VALUES (%s,%s,%s,%s)
               ON CONFLICT (request_id) DO UPDATE
               SET helpful=EXCLUDED.helpful,comment=EXCLUDED.comment,updated=now()""",
            (request_id, user["id"], payload.helpful, payload.comment.strip()),
        )
        audit(connection, "feedback", "recorded", user["id"], request_id)
    return {"status": "recorded"}


@router.post("/api/requests/{request_id}/clarify", response_model=ResponseEnvelope)
async def clarify(request: Request, request_id: uuid.UUID, payload: Clarification, user: User) -> ResponseEnvelope:
    id_ = str(request_id)
    async with exclusive(id_):
        with db() as connection:
            row, current, _ = authorized_request(connection, id_, user["id"])
            if row["state"] != "needs_clarification":
                raise HTTPException(409, "La demande n’attend pas de clarification.")
            equipment_id = payload.equipment_id or row["equipment_id"]
            if equipment_id:
                equipment_access(connection, current, equipment_id)
            new_input = row["input"] | {
                "question": f"{row['input']['question']}\n{payload.answer}"[:4000],
                "clarified": True,
            }
            connection.execute(
                "UPDATE requests SET input=%s,equipment_id=%s WHERE id=%s",
                (Jsonb(new_input), equipment_id, id_),
            )
            activate(connection, id_, "running")
        await run(request.app.state.checkpointer, graph_state(id_, user))
    return get_result(id_, user["id"])


@router.post("/api/requests/{request_id}/resume", response_model=ResponseEnvelope)
async def resume(request: Request, request_id: uuid.UUID, user: User) -> ResponseEnvelope:
    id_ = str(request_id)
    state = graph_state(id_, user)
    async with exclusive(id_):
        with db() as connection:
            row, _, _ = authorized_request(connection, id_, user["id"])
        if row["state"] == "creating":
            await create_ticket(state)
        else:
            error = (row["response"] or {}).get("error") or {}
            retryable_failure = row["state"] == "failed" and error.get("retryable") is True
            if row["state"] == "running" or retryable_failure:
                await run(request.app.state.checkpointer, state)
    return get_result(id_, user["id"])


def draft_request(draft_id: uuid.UUID, user: dict) -> str:
    with db() as connection:
        row = connection.execute("SELECT request_id FROM drafts WHERE id=%s", (draft_id,)).fetchone()
        if not row:
            raise Denied()
        id_ = str(row["request_id"])
        authorized_request(connection, id_, user["id"])
        return id_


@router.patch("/api/tickets/drafts/{draft_id}", response_model=ResponseEnvelope)
async def edit_draft(draft_id: uuid.UUID, payload: EditDraft, user: User) -> ResponseEnvelope:
    id_ = draft_request(draft_id, user)
    async with exclusive(id_):
        with db() as connection:
            row, _, _ = authorized_request(connection, id_, user["id"])
            draft = load_draft(connection, id_)
            if row["state"] != "pending_approval" or draft["version"] != payload.draft_version:
                raise HTTPException(409, "Ce brouillon ne peut plus être modifié.")
            version = draft["version"] + 1
            new_hash = draft_hash(draft["equipment_id"], payload.title, payload.description, version)
            updated = connection.execute(
                "UPDATE drafts SET version=%s,title=%s,description=%s,hash=%s WHERE id=%s RETURNING *",
                (version, payload.title, payload.description, new_hash, draft_id),
            ).fetchone()
            connection.execute("UPDATE approvals SET revoked=true WHERE draft_id=%s", (draft_id,))
            response = envelope(row, "pending_approval", "Brouillon à relire.", proposed_action=public_draft(updated))
            connection.execute(
                "UPDATE requests SET response=%s WHERE id=%s",
                (Jsonb(response.model_dump(mode="json")), id_),
            )
    return response


@router.post("/api/tickets/drafts/{draft_id}/approve", response_model=ResponseEnvelope)
async def approve_draft(request: Request, draft_id: uuid.UUID, payload: Decision, user: User) -> ResponseEnvelope:
    id_ = draft_request(draft_id, user)
    state = graph_state(id_, user)
    async with exclusive(id_):
        with db() as connection:
            row, current, _ = authorized_request(connection, id_, user["id"])
            draft = load_draft(connection, id_)
            if current["role"] not in {"manager", "technician"}:
                raise Denied()
            if (draft["version"], draft["hash"]) != (payload.draft_version, payload.draft_hash):
                raise HTTPException(409, "Le brouillon a changé. Relisez la version actuelle.")
            if row["state"] == "completed":
                return result_response(connection, row, current)
            if row["state"] not in {"pending_approval", "creating"}:
                raise HTTPException(409, "Ce brouillon ne peut être approuvé.")
            approve(connection, user["id"], draft, payload)
            activate(connection, id_, "creating")
        if row["state"] == "creating":
            await create_ticket(state)
        else:
            await run(request.app.state.checkpointer, state, "approve")
    return get_result(id_, user["id"])


@router.post("/api/tickets/drafts/{draft_id}/reject", response_model=ResponseEnvelope)
async def reject_draft(request: Request, draft_id: uuid.UUID, payload: Decision, user: User) -> ResponseEnvelope:
    id_ = draft_request(draft_id, user)
    async with exclusive(id_):
        with db() as connection:
            row, _, _ = authorized_request(connection, id_, user["id"])
            draft = load_draft(connection, id_)
            if row["state"] != "pending_approval" or (
                draft["version"], draft["hash"]
            ) != (payload.draft_version, payload.draft_hash):
                raise HTTPException(409, "Ce brouillon a changé ou a déjà été traité.")
            connection.execute("UPDATE approvals SET revoked=true WHERE draft_id=%s", (draft_id,))
            audit(connection, "approval", "rejected", user["id"], id_)
        await run(request.app.state.checkpointer, graph_state(id_, user), "reject")
    return get_result(id_, user["id"])


@router.get("/api/evidence/{element_id}/page")
def evidence_page(element_id: uuid.UUID, user: User) -> Response:
    with db() as connection:
        rows = evidence_query(connection, [str(element_id)], user["groups"])
        if not rows:
            raise Denied()
        source = connection.execute(
            "SELECT object_key FROM document_versions WHERE id=%s", (rows[0]["version_id"],),
        ).fetchone()
        audit(connection, "evidence.page", "allowed", user["id"])
    image = page_image(get(source["object_key"], MAX_PDF), rows[0]["page"], rows[0]["bbox"])
    return Response(image, media_type="image/jpeg", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@router.get("/api/evidence/{element_id}")
def evidence(element_id: uuid.UUID, user: User) -> Response:
    with db() as connection:
        rows = evidence_query(connection, [str(element_id)], user["groups"])
        if not rows:
            raise Denied()
        row = rows[0]
        audit(connection, "evidence", "allowed", user["id"])
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if row["object_key"]:
        return Response(get(row["object_key"], MAX_IMAGE), media_type="image/jpeg", headers=headers)
    return JSONResponse({
        "element_id": str(element_id), "document_id": str(row["document_id"]),
        "document_version": str(row["version"]), "page": row["page"],
        "page_label": row["page_label"], "bbox": row["bbox"], "title": row["title"], "text": row["body"],
    }, headers=headers)
