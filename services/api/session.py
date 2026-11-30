from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.security.identity import Denied, session_user, start_session
from schemas.maintenance import LoginInput

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


def authenticated(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> dict:
    if not credentials or len(credentials.credentials) != 43:
        raise HTTPException(401, "Authentification requise.")
    try:
        return session_user(credentials.credentials)
    except Denied:
        raise HTTPException(401, "Session expirée ou invalide.") from None


User = Annotated[dict, Depends(authenticated)]


def require_admin(user: User) -> dict:
    if user["role"] != "admin":
        raise Denied()
    return user


AdminUser = Annotated[dict, Depends(require_admin)]


@router.post("/api/session")
def login(payload: LoginInput) -> dict:
    try:
        token = start_session(payload.user_id, payload.password)
    except Denied:
        raise HTTPException(401, "Identifiants invalides.") from None
    return {"access_token": token, "token_type": "bearer", "role": session_user(token)["role"]}
