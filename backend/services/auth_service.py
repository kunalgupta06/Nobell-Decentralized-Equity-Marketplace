import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import jwt, JWTError
from siwe import SiweMessage
from web3 import Web3

from config import settings
from models.nonce import Nonce
from models.user import User

# Hardcoded demo wallet addresses (never receive on-chain roles)
DEMO_WALLETS = {
    "individual": "0xdem00000000000000000000000000000000090ab",
    "startup":    "0xdem00000000000000000000000000000000beef",
    "inspector":  "0xdem0000000000000000000000000000000feed",
}


# ── Nonce ─────────────────────────────────────────────────────────────────────

async def generate_nonce(address: str) -> tuple[str, str]:
    """
    Creates a nonce, persists it for the address, and returns (nonce, siwe_message).
    Upserts so repeated /nonce calls for the same address reset the nonce.
    """
    addr_lower = address.lower()
    addr_checksum = Web3.to_checksum_address(addr_lower)
    nonce = secrets.token_hex(16)
    now_iso = datetime.now(timezone.utc).isoformat()

    siwe_message = (
        f"localhost:8000 wants you to sign in with your Ethereum account:\n"
        f"{addr_checksum}\n\n"
        f"Sign in to NoBell.\n\n"
        f"URI: http://localhost:8000\n"
        f"Version: 1\n"
        f"Chain ID: 11155111\n"
        f"Nonce: {nonce}\n"
        f"Issued At: {now_iso}"
    )

    await Nonce.get_motor_collection().find_one_and_update(
        {"wallet_address": addr_lower},
        {"$set": {"wallet_address": addr_lower, "nonce": nonce, "created_at": datetime.utcnow()}},
        upsert=True,
    )

    return nonce, siwe_message


# ── SIWE verification ─────────────────────────────────────────────────────────

async def verify_siwe_and_login(message: str, signature: str) -> User:
    """
    Parses and verifies a SIWE message+signature, checks the stored nonce,
    deletes the nonce (one-time use), upserts the user, and returns it.
    Raises ValueError with a human-readable reason on any failure.
    """
    try:
        siwe_msg = SiweMessage.from_message(message=message)
        siwe_msg.verify(signature)
    except Exception as exc:
        raise ValueError(f"SIWE verification failed: {exc}") from exc

    address = siwe_msg.address.lower()

    # Validate nonce
    stored = await Nonce.find_one({"wallet_address": address})
    if stored is None:
        raise ValueError("No nonce found for this address. Request a new one.")
    if stored.nonce != siwe_msg.nonce:
        raise ValueError("Nonce mismatch.")

    # One-time use — delete now
    await stored.delete()

    # Upsert user (create on first login)
    user = await User.find_one({"wallet_address": address})
    if user is None:
        user = User(wallet_address=address)
        await user.insert()

    return user


# ── JWT ───────────────────────────────────────────────────────────────────────

def encode_jwt(user: User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    payload: dict = {
        "sub": user.wallet_address,
        "role": user.role,
        "exp": expire,
    }
    if user.demo:
        payload["demo"] = True
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_jwt(token: str) -> dict:
    """Raises JWTError on invalid/expired token."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])


# ── Demo login ────────────────────────────────────────────────────────────────

async def demo_login(role: str) -> tuple[str, User]:
    """
    Upserts a demo user for the given role and returns (jwt_token, user).
    Raises ValueError if role is not valid.
    """
    if role not in DEMO_WALLETS:
        raise ValueError(f"Unknown role '{role}'. Must be one of: {list(DEMO_WALLETS)}")

    address = DEMO_WALLETS[role]

    # Atomic upsert via raw Motor, then re-fetch as a Beanie User document
    await User.get_motor_collection().find_one_and_update(
        {"wallet_address": address},
        {"$set": {"wallet_address": address, "role": role, "demo": True}},
        upsert=True,
    )
    user = await User.find_one({"wallet_address": address})

    token = encode_jwt(user)
    return token, user
