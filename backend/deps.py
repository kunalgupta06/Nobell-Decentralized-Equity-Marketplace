from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from models.user import User
from services.auth_service import decode_jwt

_bearer = HTTPBearer()


async def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> User:
    token = credentials.credentials
    try:
        payload = decode_jwt(token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    address: str | None = payload.get("sub")
    if not address:
        raise HTTPException(status_code=401, detail="Token missing subject.")

    user = await User.find_one({"wallet_address": address.lower()})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found.")

    # Surface demo flag from JWT onto the user object (in case DB is stale)
    if payload.get("demo"):
        user.demo = True

    return user


def require_role(role: str):
    """Factory that returns a dependency enforcing a specific role."""
    async def _check(user: User = Depends(current_user)) -> User:
        if user.role != role:
            raise HTTPException(
                status_code=403,
                detail=f"This endpoint requires role '{role}'. Your role: '{user.role}'.",
            )
        return user
    return _check
