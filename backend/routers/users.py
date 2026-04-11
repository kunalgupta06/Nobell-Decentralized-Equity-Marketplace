from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from deps import current_user, require_role
from models.user import User
from services.auth_service import encode_jwt

router = APIRouter(prefix="/users", tags=["users"])


# ── Request / Response schemas ────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    role: Literal["individual", "startup"]
    display_name: Optional[str] = None


class UserResponse(BaseModel):
    token: str
    user: dict


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/register", response_model=UserResponse)
async def register(body: RegisterRequest, user: User = Depends(current_user)):
    if user.demo:
        raise HTTPException(status_code=403, detail="Demo users cannot change their role.")
    if user.role is not None:
        raise HTTPException(status_code=400, detail="Role already set. Cannot re-register.")

    user.role = body.role
    if body.display_name:
        user.display_name = body.display_name
    await user.save()

    # Re-issue JWT with the new role baked in
    token = encode_jwt(user)
    return UserResponse(token=token, user=user.model_dump(mode="json"))


@router.get("/me")
async def get_me(user: User = Depends(current_user)):
    return {"user": user.model_dump(mode="json")}
