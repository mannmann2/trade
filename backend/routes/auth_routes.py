from fastapi import APIRouter, Depends
from pydantic import BaseModel

import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginBody(BaseModel):
    password: str


@router.post("/login")
def login(body: LoginBody) -> dict:
    return {"token": auth.login(body.password)}


@router.post("/verify")
def verify(token: str = Depends(auth.require)) -> dict:
    return {"ok": True}


@router.delete("/logout")
def logout(token: str = Depends(auth.require)) -> dict:
    auth.revoke(token)
    return {"ok": True}
