import os
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row

ROOT_DSN = "DATABASE_URL"


@contextmanager
def db(*, autocommit: bool = False) -> Iterator[Connection]:
    with psycopg.connect(
        os.environ[ROOT_DSN], row_factory=dict_row, autocommit=autocommit,
        connect_timeout=3, options="-c statement_timeout=4500 -c lock_timeout=3500",
    ) as connection:
        yield connection


def audit(connection: Connection, event: str, result: str, user_id=None, request_id=None) -> None:
    connection.execute(
        "INSERT INTO audit_events (user_id, request_id, event, result) VALUES (%s,%s,%s,%s)",
        (user_id, request_id, event, result),
    )
