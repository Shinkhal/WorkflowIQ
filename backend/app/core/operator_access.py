"""Shared access checks for internal operator endpoints."""

import os
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)
OperatorCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def operator_token() -> str:
    token = os.getenv("WORKFLOWIQ_ANALYTICS_TOKEN", "")
    if len(token) < 32 or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("An operator access token is required.")
    return token


def require_operator(credentials: HTTPAuthorizationCredentials | None, token: str) -> None:
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode("utf-8"), token.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=401, detail="Invalid analytics credentials",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )
