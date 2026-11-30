import hmac
import os
from types import SimpleNamespace
from urllib.parse import parse_qs

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from oauthlib.oauth2 import BackendApplicationServer, RequestValidator

from core.security.database import db
from core.security.identity import digest
from services.mcp_maintenance.config import CLIENT_ID, SCOPE, issuer, resource

router = APIRouter()


class MaintenanceOAuth(RequestValidator):
    def authenticate_client(self, request, *args, **kwargs) -> bool:
        secret = request.client_secret or ""
        if request.client_id != CLIENT_ID or not hmac.compare_digest(
            secret.encode(), os.environ["MCP_CLIENT_SECRET"].encode()
        ):
            return False
        request.client = SimpleNamespace(client_id=CLIENT_ID)
        return True

    def validate_grant_type(self, client_id, grant_type, client, request, *args, **kwargs) -> bool:
        return client_id == CLIENT_ID and grant_type == "client_credentials"

    def validate_scopes(self, client_id, scopes, client, request, *args, **kwargs) -> bool:
        return client_id == CLIENT_ID and scopes == [SCOPE]

    def get_default_scopes(self, client_id, request, *args, **kwargs) -> list[str]:
        return [SCOPE]

    def save_bearer_token(self, token, request, *args, **kwargs) -> None:
        with db() as connection:
            connection.execute(
                """INSERT INTO mcp_tokens VALUES
                   (%s,%s,%s,%s,clock_timestamp()+%s*interval '1 second')""",
                (digest(token["access_token"]), CLIENT_ID, SCOPE, resource(), token["expires_in"]),
            )


server = BackendApplicationServer(MaintenanceOAuth(), token_expires_in=120)


@router.get("/.well-known/oauth-authorization-server")
def metadata() -> dict:
    return {
        "issuer": issuer(),
        "authorization_endpoint": issuer().rstrip("/") + "/oauth/authorize",
        "token_endpoint": issuer().rstrip("/") + "/oauth/token",
        "grant_types_supported": ["client_credentials"],
        "token_endpoint_auth_methods_supported": ["client_secret_post"],
        "scopes_supported": [SCOPE], "response_types_supported": [],
    }


@router.get("/oauth/authorize")
def authorize() -> JSONResponse:
    return JSONResponse({"error": "unsupported_response_type"}, status_code=400)


@router.post("/oauth/token")
async def access_token(request: Request) -> Response:
    if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 4096:
            return JSONResponse({"error": "invalid_request"}, status_code=400)
    try:
        content = body.decode("ascii")
        parameters = parse_qs(content, max_num_fields=12)
    except ValueError:
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    if parameters.get("resource") != [resource()]:
        return JSONResponse({"error": "invalid_target"}, status_code=400)
    headers, data, status = server.create_token_response(
        issuer().rstrip("/") + "/oauth/token", http_method="POST", body=content,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    return Response(data, status_code=status, headers=headers, media_type="application/json")
