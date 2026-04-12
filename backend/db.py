"""
Database initialisation for NoBell.
"""

import ssl as _ssl
import certifi
import os

os.environ['SSL_CERT_FILE'] = certifi.where()

from typing import Optional

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient

from config import settings

_client: Optional[AsyncIOMotorClient] = None


async def init_db() -> None:
    global _client
    from models.user import User
    from models.nonce import Nonce

    _client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        maxPoolSize=10,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=5000,
    )
    db = _client[settings.MONGODB_DB]
    await init_beanie(database=db, document_models=[User, Nonce])