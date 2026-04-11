from datetime import datetime
from typing import Literal, Optional

from beanie import Document
from pymongo import IndexModel, ASCENDING
from pydantic import Field


class User(Document):
    wallet_address: str  # always lowercase
    role: Optional[Literal["individual", "startup", "inspector"]] = None
    display_name: Optional[str] = None
    demo: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "users"
        indexes = [
            IndexModel([("wallet_address", ASCENDING)], unique=True),
        ]
