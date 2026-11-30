import uuid
from typing import Any
from urllib.parse import urlsplit

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from psycopg import Error as DatabaseError
from starlette.responses import JSONResponse

from core.security.approvals import draft_hash
from core.security.database import audit, db
from core.security.identity import Denied, digest, equipment_access, identity
from schemas.maintenance import (
    ApprovalToken,
    Description,
    EquipmentId,
    History,
    OpenTickets,
    TicketCreated,
    Title,
)
from services.mcp_maintenance.config import CLIENT_ID, SCOPE, issuer, resource


class TokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        if len(token) > 256:
            return None
        with db() as connection:
            row = connection.execute(
                """SELECT client_id,scope,resource,expires FROM mcp_tokens
                   WHERE digest=%s AND resource=%s AND expires>clock_timestamp()""",
                (digest(token), resource()),
            ).fetchone()
        if not row or row["client_id"] != CLIENT_ID:
            return None
        return AccessToken(
            token=token, client_id=row["client_id"], scopes=[row["scope"]],
            resource=row["resource"], expires_at=int(row["expires"].timestamp()),
        )


server = MCPServer(
    "mcp-maintenance", token_verifier=TokenVerifier(),
    auth=AuthSettings.model_validate({
        "issuer_url": issuer(), "resource_server_url": resource(),
        "required_scopes": [SCOPE], "validate_token_resource": True,
    }),
)


def request_meta(ctx: Context) -> dict[str, Any]:
    return ctx.request_context.meta or {}


def actor(connection, ctx: Context, equipment_id: str, tool: str) -> tuple[dict, dict]:
    auth = get_access_token()
    reference = request_meta(ctx).get("maintidoc/context")
    if not auth or not isinstance(reference, str) or len(reference) != 43:
        raise Denied()
    row = connection.execute(
        """UPDATE mcp_contexts SET used_at=clock_timestamp()
           WHERE digest=%s AND client_id=%s AND tool=%s AND used_at IS NULL
           AND expires>clock_timestamp() AND EXISTS (
             SELECT 1 FROM requests r WHERE r.id=mcp_contexts.request_id
             AND r.equipment_id=%s AND r.user_id=mcp_contexts.user_id
           ) RETURNING user_id,request_id""",
        (digest(reference), auth.client_id, tool, equipment_id),
    ).fetchone()
    if not row:
        raise Denied()
    user = identity(connection, row["user_id"], lock=True)
    equipment_access(connection, user, equipment_id)
    return user, row


def must_be_active(connection, request_id: uuid.UUID) -> dict:
    row = connection.execute(
        """SELECT * FROM requests WHERE id=%s AND deadline>clock_timestamp()""",
        (request_id,),
    ).fetchone()
    if not row:
        raise Denied()
    connection.execute(
        """SELECT set_config('statement_timeout',
           GREATEST(1, LEAST(4500, FLOOR(EXTRACT(epoch FROM
           (deadline-clock_timestamp()))*1000)))::text, true)
           FROM requests WHERE id=%s""", (request_id,),
    )
    return row


@server.tool()
def get_equipment_history(equipment_id: EquipmentId, ctx: Context) -> History:
    try:
        with db() as connection:
            user, reference = actor(connection, ctx, equipment_id, "get_equipment_history")
            must_be_active(connection, reference["request_id"])
            rows = connection.execute(
                """SELECT id AS intervention_id,date::text,status,description FROM interventions
                   WHERE equipment_id=%s ORDER BY date DESC,id LIMIT 20""", (equipment_id,),
            ).fetchall()
            audit(connection, "mcp.history", "ok", user["id"], reference["request_id"])
        return History(items=rows)
    except Denied:
        raise ToolError("Accès refusé.") from None


@server.tool()
def get_open_tickets(equipment_id: EquipmentId, ctx: Context) -> OpenTickets:
    try:
        with db() as connection:
            user, reference = actor(connection, ctx, equipment_id, "get_open_tickets")
            must_be_active(connection, reference["request_id"])
            rows = connection.execute(
                """SELECT id AS ticket_id,created_at,status,title FROM tickets WHERE equipment_id=%s
                   AND status='open' ORDER BY created_at DESC,id LIMIT 20""", (equipment_id,),
            ).fetchall()
            for row in rows:
                row["created_at"] = row["created_at"].isoformat()
            audit(connection, "mcp.open_tickets", "ok", user["id"], reference["request_id"])
        return OpenTickets(items=rows)
    except Denied:
        raise ToolError("Accès refusé.") from None


def commit_ticket(connection, ctx: Context, equipment_id, title, description, token) -> str:
    user, reference = actor(connection, ctx, equipment_id, "create_ticket")
    if user["role"] not in {"manager", "technician"}:
        raise Denied()
    request = must_be_active(connection, reference["request_id"])
    if request["state"] not in {"creating", "completed"}:
        raise Denied()
    try:
        key = uuid.UUID(request_meta(ctx).get("maintidoc/idempotency-key", ""))
    except (ValueError, AttributeError, TypeError):
        raise Denied() from None
    draft = connection.execute(
        """SELECT * FROM drafts WHERE idempotency_key=%s AND request_id=%s FOR SHARE""",
        (key, request["id"]),
    ).fetchone()
    if not draft or draft["hash"] != draft_hash(equipment_id, title, description, draft["version"]):
        raise Denied()
    approval = connection.execute(
        """SELECT *, expires>clock_timestamp() AS valid FROM approvals
           WHERE token_digest=%s AND draft_id=%s FOR UPDATE""",
        (digest(token), draft["id"]),
    ).fetchone()
    if not approval or approval["revoked"] or (
        approval["user_id"], approval["draft_hash"], approval["permission"]
    ) != (user["id"], draft["hash"], "ticket:create"):
        raise Denied()
    ticket = connection.execute(
        "SELECT id FROM tickets WHERE idempotency_key=%s AND approval_id=%s",
        (key, approval["id"]),
    ).fetchone()
    if ticket and approval["consumed"]:
        return ticket["id"]
    if approval["consumed"] or not approval["valid"]:
        raise Denied()
    ticket_id = f"TKT-{uuid.uuid4().hex}"
    claimed = connection.execute(
        """UPDATE approvals SET consumed=clock_timestamp()
           WHERE id=%s AND expires>clock_timestamp()
           AND EXISTS (SELECT 1 FROM requests WHERE id=%s AND deadline>clock_timestamp())
           RETURNING id""",
        (approval["id"], request["id"]),
    ).fetchone()
    if not claimed:
        raise Denied()
    connection.execute(
        """INSERT INTO tickets (id,equipment_id,title,description,status,approval_id,idempotency_key)
           VALUES (%s,%s,%s,%s,'open',%s,%s)""",
        (ticket_id, equipment_id, title, description, approval["id"], key),
    )
    audit(connection, "mcp.create_ticket", "created", user["id"], request["id"])
    return ticket_id


@server.tool()
def create_ticket(
    equipment_id: EquipmentId, title: Title, description: Description,
    approval_token: ApprovalToken, ctx: Context,
) -> TicketCreated:
    try:
        with db() as connection:
            ticket_id = commit_ticket(connection, ctx, equipment_id, title, description, approval_token)
        return TicketCreated(ticket_id=ticket_id)
    except Denied:
        with db() as connection:
            audit(connection, "mcp.create_ticket", "denied")
        raise ToolError("Création refusée.") from None


@server.custom_route("/health", methods=["GET"])
async def health(_request):
    return JSONResponse({"status": "ok"})


@server.custom_route("/ready", methods=["GET"])
async def ready(_request):
    try:
        with db() as connection:
            connection.execute("SELECT id FROM equipment LIMIT 1")
    except (DatabaseError, KeyError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ready"})


app = server.streamable_http_app(
    transport_security=TransportSecuritySettings(allowed_hosts=[urlsplit(resource()).netloc]),
)
