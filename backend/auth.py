"""Single-password auth. Issued tokens stored in sqlite."""
import secrets

from fastapi import HTTPException, Request

import db
from config import DASH_PASSWORD


def login(password: str) -> str:
    if not DASH_PASSWORD or password != DASH_PASSWORD:
        raise HTTPException(401, "wrong password")
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO auth_tokens (token) VALUES (?)", token)
    return token


def is_valid(token: str) -> bool:
    return db.query_one("SELECT 1 FROM auth_tokens WHERE token = ?", token) is not None


def require(request: Request) -> str:
    """Dependency: pull token from Authorization header or `t` query param."""
    auth = request.headers.get("authorization", "")
    token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else request.query_params.get("t", "")
    if not token or not is_valid(token):
        raise HTTPException(401, "unauthorized")
    return token


def revoke(token: str) -> None:
    db.execute("DELETE FROM auth_tokens WHERE token = ?", token)
