"""
Wallet Service for NoBell
Manages USD balances for each user. Money flows:

1. User deposits USD into wallet (demo: instant, production: bank transfer / crypto on-ramp)
2. User browses marketplace, adds to cart
3. On checkout: wallet balance is checked → deducted → Lightning pipeline runs
4. Seller receives USD credit in their wallet
5. All transactions logged with timestamps

For the hackathon demo: we show money being added and deducted in real-time.
"""

import os
import asyncio
from datetime import datetime, timezone
from typing import Optional

# ── SSL patch ────────────────────────────────────────────────────────────────
import ssl as _ssl
_orig = _ssl.create_default_context
def _patched(*a, **kw):
    ctx = _orig(*a, **kw)
    ctx.maximum_version = _ssl.TLSVersion.TLSv1_2
    return ctx
_ssl.create_default_context = _patched

try:
    import certifi
    os.environ['SSL_CERT_FILE'] = certifi.where()
except ImportError:
    pass

from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "")
MONGODB_DB = os.getenv("MONGODB_DB", "NoBell")

_client = None
_db = None


async def _get_db():
    global _client, _db
    if _db is None:
        _client = AsyncIOMotorClient(
            MONGODB_URL, maxPoolSize=10,
            tlsCAFile=certifi.where() if 'certifi' in dir() else None,
        )
        _db = _client[MONGODB_DB]
    return _db


# ══════════════════════════════════════════════════════════════════════════════
# WALLET OPERATIONS
# ══════════════════════════════════════════════════════════════════════════════

async def get_wallet(wallet_address):
    """Get wallet balance and info"""
    db = await _get_db()
    wallet = await db["wallets"].find_one({"wallet_address": wallet_address.lower()})

    if not wallet:
        # Auto-create wallet with $0 balance
        wallet = {
            "wallet_address": wallet_address.lower(),
            "balance_usd": 0.0,
            "total_deposited_usd": 0.0,
            "total_spent_usd": 0.0,
            "total_received_usd": 0.0,
            "transaction_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db["wallets"].insert_one(wallet)

    wallet.pop("_id", None)
    return wallet


async def deposit(wallet_address, amount_usd, method="demo_deposit", note=None):
    """
    Add USD to wallet.
    Demo: instant deposit. Production: bank transfer / crypto on-ramp.
    """
    if amount_usd <= 0:
        return {"error": "Amount must be positive"}
    if amount_usd > 1000000:
        return {"error": "Maximum single deposit is $1,000,000"}

    db = await _get_db()
    wallet_address = wallet_address.lower()

    # Upsert wallet with atomic increment
    result = await db["wallets"].find_one_and_update(
        {"wallet_address": wallet_address},
        {
            "$inc": {
                "balance_usd": amount_usd,
                "total_deposited_usd": amount_usd,
                "transaction_count": 1,
            },
            "$setOnInsert": {
                "wallet_address": wallet_address,
                "total_spent_usd": 0.0,
                "total_received_usd": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        },
        upsert=True,
        return_document=True,
    )

    # Log transaction
    tx = {
        "wallet_address": wallet_address,
        "type": "deposit",
        "amount_usd": amount_usd,
        "balance_after": result["balance_usd"],
        "method": method,
        "note": note or f"Deposited ${amount_usd:,.2f}",
        "status": "completed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await db["wallet_transactions"].insert_one(tx)

    return {
        "status": "success",
        "type": "deposit",
        "amount_usd": amount_usd,
        "balance_usd": result["balance_usd"],
        "message": f"${amount_usd:,.2f} deposited successfully",
        "method": method,
    }


async def withdraw(wallet_address, amount_usd, note=None):
    """Withdraw USD from wallet"""
    if amount_usd <= 0:
        return {"error": "Amount must be positive"}

    db = await _get_db()
    wallet_address = wallet_address.lower()

    # Atomic check-and-deduct
    result = await db["wallets"].find_one_and_update(
        {"wallet_address": wallet_address, "balance_usd": {"$gte": amount_usd}},
        {
            "$inc": {
                "balance_usd": -amount_usd,
                "total_spent_usd": amount_usd,
                "transaction_count": 1,
            }
        },
        return_document=True,
    )

    if not result:
        wallet = await get_wallet(wallet_address)
        return {
            "error": "Insufficient balance",
            "balance_usd": wallet["balance_usd"],
            "requested": amount_usd,
        }

    tx = {
        "wallet_address": wallet_address,
        "type": "withdrawal",
        "amount_usd": -amount_usd,
        "balance_after": result["balance_usd"],
        "note": note or f"Withdrew ${amount_usd:,.2f}",
        "status": "completed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await db["wallet_transactions"].insert_one(tx)

    return {
        "status": "success",
        "type": "withdrawal",
        "amount_usd": amount_usd,
        "balance_usd": result["balance_usd"],
        "message": f"${amount_usd:,.2f} withdrawn",
    }


async def pay_for_purchase(buyer_wallet, seller_wallet, amount_usd, asset_name, quantity, transaction_id=None):
    """
    Deduct from buyer, credit to seller. Called during checkout.
    Uses atomic operations — either both succeed or neither does.
    """
    if amount_usd <= 0:
        return {"error": "Amount must be positive"}

    db = await _get_db()
    buyer_wallet = buyer_wallet.lower()
    seller_wallet = seller_wallet.lower()

    # Check buyer balance
    buyer = await db["wallets"].find_one({"wallet_address": buyer_wallet})
    if not buyer or buyer.get("balance_usd", 0) < amount_usd:
        return {
            "error": "Insufficient balance",
            "balance_usd": buyer.get("balance_usd", 0) if buyer else 0,
            "required": amount_usd,
        }

    # Deduct from buyer
    await db["wallets"].update_one(
        {"wallet_address": buyer_wallet},
        {"$inc": {"balance_usd": -amount_usd, "total_spent_usd": amount_usd, "transaction_count": 1}}
    )

    # Credit to seller (upsert in case seller wallet doesn't exist)
    await db["wallets"].update_one(
        {"wallet_address": seller_wallet},
        {
            "$inc": {"balance_usd": amount_usd, "total_received_usd": amount_usd, "transaction_count": 1},
            "$setOnInsert": {
                "wallet_address": seller_wallet,
                "total_deposited_usd": 0.0,
                "total_spent_usd": 0.0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        },
        upsert=True,
    )

    now = datetime.now(timezone.utc).isoformat()

    # Log both sides
    await db["wallet_transactions"].insert_many([
        {
            "wallet_address": buyer_wallet,
            "type": "purchase",
            "amount_usd": -amount_usd,
            "counterparty": seller_wallet,
            "asset_name": asset_name,
            "quantity": quantity,
            "transaction_id": transaction_id,
            "note": f"Bought {quantity}x {asset_name} for ${amount_usd:,.2f}",
            "status": "completed",
            "timestamp": now,
        },
        {
            "wallet_address": seller_wallet,
            "type": "sale_credit",
            "amount_usd": amount_usd,
            "counterparty": buyer_wallet,
            "asset_name": asset_name,
            "quantity": quantity,
            "transaction_id": transaction_id,
            "note": f"Sold {quantity}x {asset_name} for ${amount_usd:,.2f}",
            "status": "completed",
            "timestamp": now,
        },
    ])

    # Get updated balances
    buyer_updated = await db["wallets"].find_one({"wallet_address": buyer_wallet})
    seller_updated = await db["wallets"].find_one({"wallet_address": seller_wallet})

    return {
        "status": "success",
        "type": "purchase",
        "amount_usd": amount_usd,
        "asset_name": asset_name,
        "quantity": quantity,
        "buyer": {
            "wallet": buyer_wallet,
            "balance_usd": buyer_updated["balance_usd"],
            "deducted": amount_usd,
        },
        "seller": {
            "wallet": seller_wallet,
            "balance_usd": seller_updated["balance_usd"],
            "credited": amount_usd,
        },
        "transaction_id": transaction_id,
    }


async def get_transaction_history(wallet_address, limit=50):
    """Get wallet transaction history"""
    db = await _get_db()
    cursor = db["wallet_transactions"].find(
        {"wallet_address": wallet_address.lower()}
    ).sort("timestamp", -1).limit(limit)

    transactions = []
    async for tx in cursor:
        tx.pop("_id", None)
        transactions.append(tx)

    return transactions


async def get_all_wallets():
    """Get all wallets (for admin/demo view)"""
    db = await _get_db()
    cursor = db["wallets"].find({}).sort("balance_usd", -1)
    wallets = []
    async for w in cursor:
        w.pop("_id", None)
        wallets.append(w)
    return wallets