import hashlib
import hmac
import secrets

from psycopg import Connection

from core.security.database import db


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    hashed = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{hashed.hex()}"


def check_password(password: str, expected: str) -> bool:
    salt = bytes.fromhex(expected.partition(":")[0])
    return hmac.compare_digest(hash_password(password, salt), expected)


DUMMY_PASSWORD = hash_password(secrets.token_urlsafe())


class Denied(Exception):
    pass


def identity(connection: Connection, user_id: str, *, lock: bool = False) -> dict:
    statement = "SELECT id, role FROM app_users WHERE id=%s AND active"
    user = connection.execute(statement + (" FOR SHARE" if lock else ""), (user_id,)).fetchone()
    if user is None:
        raise Denied()
    rows = connection.execute("SELECT group_id FROM memberships WHERE user_id=%s", (user_id,))
    return {**user, "groups": [row["group_id"] for row in rows]}


def equipment_access(connection: Connection, user: dict, equipment_id: str) -> dict:
    equipment = connection.execute(
        """SELECT e.* FROM equipment e WHERE e.id=%s AND EXISTS (
           SELECT 1 FROM equipment_acl a
           WHERE a.equipment_id=e.id AND a.group_id=ANY(%s::text[]))""",
        (equipment_id, user["groups"]),
    ).fetchone()
    if equipment is None:
        raise Denied()
    return equipment


def session_user(token: str) -> dict:
    with db() as connection:
        row = connection.execute(
            "SELECT user_id FROM sessions WHERE digest=%s AND expires>clock_timestamp()",
            (digest(token),),
        ).fetchone()
        if not row:
            raise Denied()
        return identity(connection, row["user_id"])


def start_session(user_id: str, password: str) -> str:
    with db() as connection:
        row = connection.execute(
            "SELECT password_hash FROM app_users WHERE id=%s AND active", (user_id,)
        ).fetchone()
        if not check_password(password, row["password_hash"] if row else DUMMY_PASSWORD) or not row:
            raise Denied()
        token = secrets.token_urlsafe(32)
        connection.execute(
            "INSERT INTO sessions VALUES (%s,%s,clock_timestamp()+interval '8 hours')",
            (digest(token), user_id),
        )
        return token
