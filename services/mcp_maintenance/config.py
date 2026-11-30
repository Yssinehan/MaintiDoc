import os

CLIENT_ID = "maintidoc-api"
SCOPE = "maintenance:invoke"


def issuer() -> str:
    return os.environ.get("OAUTH_ISSUER", "https://api:8000")


def resource() -> str:
    return os.environ.get("MCP_URL", "https://mcp-maintenance:8001/mcp")
