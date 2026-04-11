from datetime import datetime

from beanie import Document
from pymongo import IndexModel, ASCENDING
from pydantic import Field


class Nonce(Document):
    wallet_address: str  # always lowercase
    nonce: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "nonces"
        indexes = [
            IndexModel([("wallet_address", ASCENDING)], unique=True),
            # TTL index: MongoDB auto-deletes documents 300 seconds after created_at
            IndexModel([("created_at", ASCENDING)], expireAfterSeconds=300),
        ]
