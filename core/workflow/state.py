import asyncio
import time
from contextlib import asynccontextmanager

from psycopg.types.json import Jsonb

from core.security.database import db
from core.security.identity import Denied, equipment_access, identity
from schemas.response import ErrorDetail, ResponseEnvelope


class BudgetExceeded(Exception):
    pass


class RequestBusy(Exception):
    pass


@asynccontextmanager
async def exclusive(request_id: str):
    end = time.monotonic() + 10
    with db(autocommit=True) as connection:
        while not connection.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s,0)) AS acquired", (request_id,),
        ).fetchone()["acquired"]:
            if time.monotonic() >= end:
                raise RequestBusy()
            await asyncio.sleep(0.05)
        try:
            yield
        finally:
            connection.execute("SELECT pg_advisory_unlock(hashtextextended(%s,0))", (request_id,))


def authorized_request(connection, request_id: str, user_id: str) -> tuple[dict, dict, dict | None]:
    request = connection.execute(
        "SELECT * FROM requests WHERE id=%s AND user_id=%s", (request_id, user_id),
    ).fetchone()
    if not request:
        raise Denied()
    user = identity(connection, user_id)
    equipment = equipment_access(connection, user, request["equipment_id"]) if request["equipment_id"] else None
    return request, user, equipment


def envelope(request: dict, status: str, answer: str = "", **fields) -> ResponseEnvelope:
    values = {
        "request_id": str(request["id"]), "trace_id": str(request["trace_id"]), "status": status,
        "answer": answer, "citations": [], "uncertainties": [], "clarification_question": None,
        "proposed_action": None,
    }
    return ResponseEnvelope.model_validate(values | fields)


def fail(request: dict, code: str, answer: str, retryable: bool = False) -> ResponseEnvelope:
    return envelope(request, "failed", error=ErrorDetail(code=code, message=answer, retryable=retryable))


def save(request_id: str, answer: ResponseEnvelope, state: str | None = None) -> None:
    with db() as connection:
        connection.execute(
            "UPDATE requests SET response=%s,state=%s WHERE id=%s",
            (Jsonb(answer.model_dump(mode="json")), state or answer.status, request_id),
        )


def pause(request_id: str, answer: ResponseEnvelope) -> None:
    with db() as connection:
        connection.execute(
            """UPDATE requests SET response=%s,state=%s,
               remaining_ms=GREATEST(0,FLOOR(EXTRACT(epoch FROM
               (deadline-clock_timestamp()))*1000)), deadline=NULL WHERE id=%s""",
            (Jsonb(answer.model_dump(mode="json")), answer.status, request_id),
        )


def activate(connection, request_id: str, state: str) -> None:
    connection.execute(
        """UPDATE requests SET state=%s,
           deadline=COALESCE(deadline, clock_timestamp()+remaining_ms*interval '1 millisecond')
           WHERE id=%s""", (state, request_id),
    )


def remaining(request_id: str) -> float:
    with db() as connection:
        row = connection.execute(
            """SELECT EXTRACT(epoch FROM (deadline-clock_timestamp())) AS seconds
               FROM requests WHERE id=%s""", (request_id,),
        ).fetchone()
    if not row or row["seconds"] is None or row["seconds"] <= 0:
        raise BudgetExceeded()
    return float(row["seconds"])


def reserve(request_id: str, kind: str) -> None:
    sql = {
        "model": """UPDATE requests SET model_calls=model_calls+1
                    WHERE id=%s AND deadline>clock_timestamp() AND model_calls<6 RETURNING id""",
        "mcp": """UPDATE requests SET mcp_calls=mcp_calls+1
                  WHERE id=%s AND deadline>clock_timestamp() AND mcp_calls<3 RETURNING id""",
    }[kind]
    with db() as connection:
        if not connection.execute(sql, (request_id,)).fetchone():
            raise BudgetExceeded()
