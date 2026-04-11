from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from config import settings
from services.auth_service import (
    demo_login,
    encode_jwt,
    generate_nonce,
    verify_siwe_and_login,
)

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Request / Response schemas ────────────────────────────────────────────────

class NonceRequest(BaseModel):
    address: str


class NonceResponse(BaseModel):
    nonce: str
    message: str


class LoginRequest(BaseModel):
    message: str
    signature: str


class DemoLoginRequest(BaseModel):
    role: str


class AuthResponse(BaseModel):
    token: str
    user: dict


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/nonce", response_model=NonceResponse)
async def request_nonce(body: NonceRequest):
    nonce, message = await generate_nonce(body.address)
    return NonceResponse(nonce=nonce, message=message)


@router.post("/login", response_model=AuthResponse)
async def login(body: LoginRequest):
    try:
        user = await verify_siwe_and_login(body.message, body.signature)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    token = encode_jwt(user)
    return AuthResponse(token=token, user=user.model_dump(mode="json"))


@router.post("/demo-login", response_model=AuthResponse)
async def demo_login_endpoint(body: DemoLoginRequest):
    if not settings.DEMO_MODE_ENABLED:
        raise HTTPException(status_code=404)
    try:
        token, user = await demo_login(body.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return AuthResponse(token=token, user=user.model_dump(mode="json"))
