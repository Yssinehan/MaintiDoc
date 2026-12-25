import hashlib
import uuid
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import Field

from core.ingestion.objects import MAX_PDF, put, remove
from core.security.database import audit, db
from core.workflow.state import exclusive
from schemas.response import ContractModel
from services.api.session import AdminUser

router = APIRouter()


class Groups(ContractModel):
    groups: list[str] = Field(max_length=32)


def validate_groups(connection, groups: list[str]) -> None:
    present = connection.execute("SELECT id FROM app_groups WHERE id=ANY(%s::text[])", (groups,)).fetchall()
    if len(present) != len(set(groups)):
        raise HTTPException(422, "Groupe inconnu.")


@router.post("/api/admin/documents", status_code=202)
async def import_document(
    _user: AdminUser,
    pdf: UploadFile,
    title: Annotated[str, Form(min_length=1, max_length=240)],
    license: Annotated[str, Form(min_length=1, max_length=250)],
    family: Annotated[str, Form(min_length=1, max_length=100)],
    group_ids: Annotated[list[str], Form(max_length=32)],
    document_id: Annotated[uuid.UUID | None, Form()] = None,
    model: Annotated[str | None, Form(max_length=120)] = None,
) -> dict:
    content = await pdf.read(MAX_PDF + 1)
    if len(content) > MAX_PDF:
        raise HTTPException(413, "Le PDF dépasse 50 Mo.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(422, "Type PDF attendu.")
    id_, version_id = document_id or uuid.uuid4(), uuid.uuid4()
    key = "pdf/" + uuid.uuid4().hex
    async with exclusive(str(id_)):
        with db() as connection:
            validate_groups(connection, group_ids)
            if document_id and not connection.execute(
                "SELECT 1 FROM document_versions WHERE document_id=%s LIMIT 1", (document_id,),
            ).fetchone():
                raise HTTPException(404, "Document introuvable.")
        put(key, content, "application/pdf")
        try:
            with db() as connection:
                next_version = connection.execute(
                    "SELECT COALESCE(MAX(version),0)+1 AS version FROM document_versions WHERE document_id=%s",
                    (id_,),
                ).fetchone()["version"]
                connection.execute(
                    """INSERT INTO document_versions
                       (id,document_id,version,digest,title,license,family,model,object_key,status)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'queued')""",
                    (version_id, id_, next_version, hashlib.sha256(content).hexdigest(),
                     title, license, family, model, key),
                )
                for group in set(group_ids):
                    connection.execute("INSERT INTO document_acl VALUES (%s,%s)", (version_id, group))
        except Exception:
            remove(key)
            raise
    return {"job_id": str(version_id), "document_id": str(id_), "version": next_version, "status": "queued"}


@router.get("/api/admin/documents/{job_id}")
def import_status(job_id: uuid.UUID, _user: AdminUser) -> dict:
    with db() as connection:
        row = connection.execute(
            "SELECT id AS job_id,document_id,version,status FROM document_versions WHERE id=%s", (job_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Import introuvable.")
    return row


@router.get("/api/admin/operations")
def operations(_user: AdminUser) -> dict:
    with db() as connection:
        requests = connection.execute(
            """SELECT state, count(*) AS count FROM requests
               WHERE created >= now() - interval '24 hours'
               GROUP BY state ORDER BY state"""
        ).fetchall()
        documents = connection.execute(
            """SELECT status, count(*) AS count FROM document_versions
               GROUP BY status ORDER BY status"""
        ).fetchall()
        audit_events = connection.execute(
            """SELECT event, result, count(*) AS count FROM audit_events
               WHERE timestamp >= now() - interval '24 hours'
               GROUP BY event, result ORDER BY event, result"""
        ).fetchall()
    return {"requests": requests, "documents": documents, "audit_events": audit_events}


@router.get("/api/admin/feedback")
def feedback_summary(_user: AdminUser) -> dict:
    with db() as connection:
        totals = connection.execute(
            """SELECT count(*) FILTER (WHERE helpful) AS helpful,
                      count(*) FILTER (WHERE NOT helpful) AS unhelpful FROM feedback"""
        ).fetchone()
        comments = connection.execute(
            """SELECT f.updated::date::text AS date,f.helpful,left(r.input->>'question',160) AS question,f.comment
               FROM feedback f JOIN requests r ON r.id=f.request_id
               ORDER BY f.updated DESC LIMIT 20"""
        ).fetchall()
    return {**totals, "recent": comments}


@router.put("/api/admin/users/{user_id}/groups")
def change_groups(user_id: str, payload: Groups, user: AdminUser) -> dict:
    with db() as connection:
        if not connection.execute("SELECT id FROM app_users WHERE id=%s FOR UPDATE", (user_id,)).fetchone():
            raise HTTPException(404, "Utilisateur introuvable.")
        validate_groups(connection, payload.groups)
        connection.execute("DELETE FROM memberships WHERE user_id=%s", (user_id,))
        for group in set(payload.groups):
            connection.execute("INSERT INTO memberships VALUES (%s,%s)", (user_id, group))
        audit(connection, "access.groups", "updated", user["id"])
    return {"status": "updated"}


@router.put("/api/admin/documents/{job_id}/groups")
def change_document_groups(job_id: uuid.UUID, payload: Groups, user: AdminUser) -> dict:
    with db() as connection:
        if not connection.execute("SELECT id FROM document_versions WHERE id=%s FOR UPDATE", (job_id,)).fetchone():
            raise HTTPException(404, "Document introuvable.")
        validate_groups(connection, payload.groups)
        connection.execute("DELETE FROM document_acl WHERE version_id=%s", (job_id,))
        for group in set(payload.groups):
            connection.execute("INSERT INTO document_acl VALUES (%s,%s)", (job_id, group))
        audit(connection, "access.documents", "updated", user["id"])
    return {"status": "updated"}


@router.delete("/api/admin/documents/{job_id}")
def revoke_document(job_id: uuid.UUID, user: AdminUser) -> dict:
    with db() as connection:
        row = connection.execute(
            "UPDATE document_versions SET status='deleted' WHERE id=%s RETURNING object_key",
            (job_id,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Document introuvable.")
        keys = [row["object_key"]] + [
            element["object_key"] for element in connection.execute(
                "SELECT object_key FROM elements WHERE version_id=%s AND object_key IS NOT NULL",
                (job_id,),
            )
        ]
        audit(connection, "document", "deleted", user["id"])
    try:
        for key in keys:
            remove(key)
    except Exception:  # noqa: BLE001 - deletion can be retried after access has been revoked.
        raise HTTPException(503, "Accès révoqué. Suppression du stockage à reprendre.") from None
    return {"status": "deleted"}
