import hashlib
import hmac
import os
import uuid

import rfc8785
from psycopg import Connection

from core.security.database import audit
from core.security.identity import Denied, digest
from schemas.maintenance import Decision, DraftInput
from schemas.response import TicketDraft


def draft_hash(equipment_id: str, title: str, description: str, version: int) -> str:
    return hashlib.sha256(rfc8785.dumps({
        "equipment_id": equipment_id, "title": title,
        "description": description, "draft_version": version,
    })).hexdigest()


def public_draft(row: dict) -> TicketDraft:
    return TicketDraft(
        draft_id=str(row["id"]), draft_version=row["version"], draft_hash=row["hash"],
        equipment_id=row["equipment_id"], title=row["title"], description=row["description"],
    )


def load_draft(connection: Connection, request_id: str) -> dict | None:
    return connection.execute("SELECT * FROM drafts WHERE request_id=%s", (request_id,)).fetchone()


def create_draft(
    connection: Connection, request_id: str, equipment_id: str, content: DraftInput,
) -> TicketDraft:
    row = connection.execute(
        """INSERT INTO drafts VALUES (%s,%s,%s,%s,%s,1,%s,%s)
           ON CONFLICT (request_id) DO NOTHING RETURNING *""",
        (uuid.uuid4(), request_id, equipment_id, content.title, content.description,
         draft_hash(equipment_id, content.title, content.description, 1), uuid.uuid4()),
    ).fetchone()
    if not row:
        row = load_draft(connection, request_id)
    return public_draft(row)


def token_for(approval_id: uuid.UUID) -> str:
    return hmac.digest(os.environ["APPROVAL_SECRET"].encode(), approval_id.bytes, "sha256").hex()


def approve(connection: Connection, user_id: str, draft: dict, decision: Decision) -> uuid.UUID:
    if draft["version"] != decision.draft_version or draft["hash"] != decision.draft_hash:
        raise Denied()
    approval_id = uuid.uuid4()
    row = connection.execute(
        """INSERT INTO approvals (id,draft_id,user_id,token_digest,draft_hash,expires)
           VALUES (%s,%s,%s,%s,%s,clock_timestamp()+interval '5 minutes')
           ON CONFLICT (draft_id,draft_hash) DO UPDATE SET
              id=EXCLUDED.id, token_digest=EXCLUDED.token_digest, expires=EXCLUDED.expires
           WHERE approvals.consumed IS NULL AND NOT approvals.revoked
             AND approvals.expires<=clock_timestamp()
           RETURNING id""",
        (approval_id, draft["id"], user_id, digest(token_for(approval_id)), draft["hash"]),
    ).fetchone()
    if row:
        audit(connection, "approval", "granted", user_id, draft["request_id"])
        return row["id"]
    row = connection.execute(
        """SELECT id FROM approvals WHERE draft_id=%s AND draft_hash=%s AND user_id=%s
           AND NOT revoked AND (consumed IS NOT NULL OR expires>clock_timestamp())""",
        (draft["id"], draft["hash"], user_id),
    ).fetchone()
    if not row:
        raise Denied()
    return row["id"]
