"""
Database initialisation for NoBell.

IMPORTANT: ssl must be imported and patched HERE, as the very first thing,
before motor or pymongo are imported. pymongo calls ssl.create_default_context()
internally when building its TLS stack. We patch that function to cap the
maximum TLS version at 1.2, which prevents the Python 3.13 / OpenSSL 3.2
post-quantum ML-KEM key_share extension (~1184 bytes) from bloating the
ClientHello beyond what MongoDB Atlas's TLS terminator can handle.
"""

import ssl as _ssl

_orig_create_default_context = _ssl.create_default_context


def _tls12_context(*args, **kwargs) -> _ssl.SSLContext:
    ctx = _orig_create_default_context(*args, **kwargs)
    ctx.maximum_version = _ssl.TLSVersion.TLSv1_2
    return ctx


_ssl.create_default_context = _tls12_context  # patch before motor import

# ── imports after the patch ────────────────────────────────────────────────
from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient

from config import settings

_client: AsyncIOMotorClient | None = None


async def init_db() -> None:
    global _client
    from models.user import User
    from models.nonce import Nonce

    _client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        maxPoolSize=10,
        serverSelectionTimeoutMS=5000,
    )
    db = _client[settings.MONGODB_DB]
    await init_beanie(database=db, document_models=[User, Nonce])
