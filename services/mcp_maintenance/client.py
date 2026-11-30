import json
import os
import secrets
import ssl

import httpx2
from mcp import Client
from mcp.client.auth.extensions.client_credentials import ClientCredentialsOAuthProvider
from mcp.client.streamable_http import streamable_http_client
from mcp.types import RequestParamsMeta

from core.security.database import db
from core.security.identity import digest
from core.workflow.state import BudgetExceeded, remaining, reserve
from services.mcp_maintenance.config import CLIENT_ID, SCOPE, issuer, resource


class ToolRefused(Exception):
    pass


class InMemoryTokens:
    tokens = None
    client = None

    async def get_tokens(self):
        return self.tokens

    async def set_tokens(self, tokens):
        self.tokens = tokens

    async def get_client_info(self):
        return self.client

    async def set_client_info(self, client_info):
        self.client = client_info


async def call(
    request: dict, name: str, arguments: dict, *, idempotency_key: str | None = None,
) -> dict:
    request_id = str(request["id"])
    timeout = min(12.0, remaining(request_id))
    reference = secrets.token_urlsafe(32)
    with db() as connection:
        context = connection.execute(
            """INSERT INTO mcp_contexts (digest,request_id,user_id,client_id,tool,expires)
               SELECT %s,id,user_id,%s,%s,
               LEAST(deadline,clock_timestamp()+interval '60 seconds') FROM requests
               WHERE id=%s AND mcp_calls<3 AND deadline>clock_timestamp() RETURNING digest""",
            (digest(reference), CLIENT_ID, name, request_id),
        ).fetchone()
        if context is None:
            raise BudgetExceeded()
    meta = RequestParamsMeta({"maintidoc/context": reference})
    if idempotency_key:
        meta["maintidoc/idempotency-key"] = idempotency_key

    server_url = resource()

    async def charge(outbound: httpx2.Request) -> None:
        if outbound.method != "POST" or str(outbound.url) != server_url:
            return
        method = outbound.headers.get("Mcp-Method")
        if method is None:
            method = json.loads(outbound.content).get("method")
        if method == "tools/call":
            reserve(request_id, "mcp")

    auth = ClientCredentialsOAuthProvider(
        server_url=server_url, issuer=issuer(), client_id=CLIENT_ID,
        client_secret=os.environ["MCP_CLIENT_SECRET"], scope=SCOPE,
        storage=InMemoryTokens(), token_endpoint_auth_method="client_secret_post",
    )
    transport_tls = ssl.create_default_context(cafile=os.environ.get("MAINTIDOC_CA"))
    async with (
        httpx2.AsyncClient(
            auth=auth, verify=transport_tls, timeout=timeout, trust_env=False,
            event_hooks={"request": [charge]},
        ) as http,
        Client(streamable_http_client(server_url, http_client=http)) as mcp,
    ):
        result = await mcp.call_tool(name, arguments, meta=meta)
    if result.is_error:
        raise ToolRefused()
    if not isinstance(result.structured_content, dict):
        raise TypeError("Réponse MCP inattendue.")
    return result.structured_content
