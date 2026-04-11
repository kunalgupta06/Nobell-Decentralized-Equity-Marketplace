"""
Motor connection test — run from backend/ after copying .env.example to .env.

Patches ssl.create_default_context before importing motor so that pymongo's
internal TLS context is capped at TLS 1.2, avoiding the Python 3.13 /
OpenSSL 3.2 post-quantum key_share issue that causes Atlas to reset connections.
"""

# ── patch FIRST, before any motor/pymongo import ───────────────────────────
import ssl as _ssl

_orig = _ssl.create_default_context


def _tls12(*args, **kwargs) -> _ssl.SSLContext:
    ctx = _orig(*args, **kwargs)
    ctx.maximum_version = _ssl.TLSVersion.TLSv1_2
    return ctx


_ssl.create_default_context = _tls12

# ── rest of imports ────────────────────────────────────────────────────────
import asyncio
import os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv()


async def main() -> None:
    url = os.getenv("MONGODB_URL")
    if not url:
        print("ERROR: MONGODB_URL not set in .env")
        return

    print("Connecting to Atlas (TLS 1.2 patched) ...")
    client = AsyncIOMotorClient(url, maxPoolSize=2, serverSelectionTimeoutMS=10_000)

    try:
        result = await client.admin.command("ping")
        print("Atlas ping OK:", result)

        db_name = os.getenv("MONGODB_DB", "NoBell_dev")
        colls = await client[db_name].list_collection_names()
        print(f"Collections in '{db_name}':", colls or "(empty — expected)")
        print("\nSUCCESS. TLS 1.2 patch is working.")
    except Exception as e:
        print("FAILED:", type(e).__name__, e)
    finally:
        client.close()


asyncio.run(main())
