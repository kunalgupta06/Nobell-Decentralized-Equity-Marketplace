"""
Transaction Storage for NoBell
Saves checkout results, certificates, submarine swaps to MongoDB.

Two ways to use:
1. Run as a seed script to create sample transaction data
2. Import save_transaction() in your backend to store real-time transactions

Usage:
  cd backend
  source venv312/bin/activate
  python seed_transactions.py
"""

import os
import sys
import asyncio
import httpx
from datetime import datetime, timezone

# SSL patch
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
AI_INSPECTOR_URL = os.getenv("AI_INSPECTOR_URL", "http://localhost:8000")


async def save_transaction(db, checkout_result):
    """
    Save a complete checkout result to MongoDB.
    Stores in multiple collections for easy querying.
    """
    if not checkout_result or "error" in checkout_result:
        return

    checkout_id = checkout_result.get("checkout_id", "unknown")
    buyer = checkout_result.get("buyer_wallet", "unknown")
    now = datetime.now(timezone.utc).isoformat()

    # ── Save the full checkout record ────────────────────────────────────
    order = {
        "checkout_id": checkout_id,
        "buyer_wallet": buyer,
        "items_in_cart": checkout_result.get("items_in_cart", 0),
        "status": checkout_result.get("status", "unknown"),
        "message": checkout_result.get("message", ""),
        "summary": checkout_result.get("summary", {}),
        "invoice": checkout_result.get("invoice", {}),
        "portfolio_update": checkout_result.get("investor_portfolio_update", []),
        "processed_count": len(checkout_result.get("processed", [])),
        "failed_count": len(checkout_result.get("failed", [])),
        "created_at": now,
    }

    await db["orders"].update_one(
        {"checkout_id": checkout_id},
        {"$set": order},
        upsert=True,
    )

    # ── Save each processed item as a transaction ────────────────────────
    for item in checkout_result.get("processed", []):
        tx = {
            "transaction_id": item.get("transaction_id"),
            "checkout_id": checkout_id,
            "buyer_wallet": buyer,
            "asset_id": item.get("asset_id"),
            "asset_name": item.get("asset_name"),
            "listing_type": item.get("type"),
            "quantity": item.get("quantity"),
            "price_per_unit": item.get("price_per_unit"),
            "total_usd": item.get("total_usd"),
            "status": item.get("status"),
            "inspector": item.get("inspector", {}),
            "lightning": item.get("lightning", {}),
            "pipeline_stages": item.get("pipeline_stages", []),
            "certificate_id": item.get("certificate_id"),
            "created_at": now,
        }

        await db["transactions"].update_one(
            {"transaction_id": tx["transaction_id"]},
            {"$set": tx},
            upsert=True,
        )

    # ── Save certificates ────────────────────────────────────────────────
    for cert in checkout_result.get("certificates", []):
        cert["stored_at"] = now
        await db["certificates"].update_one(
            {"certificate_id": cert["certificate_id"]},
            {"$set": cert},
            upsert=True,
        )

    # ── Save failed items ────────────────────────────────────────────────
    for failed in checkout_result.get("failed", []):
        failed_record = {
            "checkout_id": checkout_id,
            "buyer_wallet": buyer,
            "asset_id": failed.get("asset_id"),
            "asset_name": failed.get("asset_name", "Unknown"),
            "reason": failed.get("reason", failed.get("error", "Unknown")),
            "inspector": failed.get("inspector", {}),
            "created_at": now,
        }
        await db["failed_transactions"].insert_one(failed_record)

    return checkout_id


async def seed():
    print("=" * 60)
    print("NoBell Transaction Seeder")
    print("=" * 60)

    # Connect to MongoDB
    client = AsyncIOMotorClient(
        MONGODB_URL, maxPoolSize=10,
        tlsCAFile=certifi.where() if 'certifi' in dir() else None,
        serverSelectionTimeoutMS=15000,
    )

    try:
        await client.admin.command("ping")
        print("Connected to MongoDB Atlas!")
    except Exception as e:
        print(f"ERROR: {e}")
        print("Make sure you're on phone hotspot.")
        sys.exit(1)

    db = client[MONGODB_DB]

    # Clear old transaction data
    for coll in ["orders", "transactions", "certificates", "failed_transactions"]:
        deleted = await db[coll].delete_many({})
        print(f"  Cleared {coll}: {deleted.deleted_count} documents")

    # ── Run sample checkouts through AI Inspector ────────────────────────
    print("\n--- Running sample checkouts ---")

    sample_checkouts = [
        {
            "name": "Kunal buys 3 companies + 1 peer",
            "buyer": "bc1q_kunal_investor",
            "cart": [
                {"asset_id": "STP-001", "quantity": 10},
                {"asset_id": "STP-002", "quantity": 5},
                {"asset_id": "STP-004", "quantity": 20},
                {"asset_id": "P2P-004", "quantity": 1},
            ],
        },
        {
            "name": "Bob buys 2 companies",
            "buyer": "bc1q_bob_investor_demo",
            "cart": [
                {"asset_id": "STP-005", "quantity": 15},
                {"asset_id": "STP-008", "quantity": 3},
            ],
        },
        {
            "name": "Charlie buys 1 company + 1 peer",
            "buyer": "bc1q_charlie_engineer_demo",
            "cart": [
                {"asset_id": "STP-010", "quantity": 8},
                {"asset_id": "P2P-001", "quantity": 2},
            ],
        },
        {
            "name": "Alice buys 1 high-risk (should fail)",
            "buyer": "bc1q_alice_founder_demo",
            "cart": [
                {"asset_id": "STP-003", "quantity": 5},
            ],
        },
        {
            "name": "Kunal second purchase",
            "buyer": "bc1q_kunal_investor",
            "cart": [
                {"asset_id": "STP-012", "quantity": 25},
                {"asset_id": "P2P-010", "quantity": 3},
            ],
        },
    ]

    async with httpx.AsyncClient(base_url=AI_INSPECTOR_URL, timeout=30.0) as http:
        for checkout in sample_checkouts:
            print(f"\n  {checkout['name']}...")

            try:
                resp = await http.post("/checkout", json={
                    "buyer_wallet": checkout["buyer"],
                    "cart": checkout["cart"],
                })

                if resp.status_code == 200:
                    result = resp.json()
                    settled = result.get("summary", {}).get("settled", 0)
                    rejected = result.get("summary", {}).get("rejected", 0)
                    total_usd = result.get("summary", {}).get("total_usd", 0)
                    certs = len(result.get("certificates", []))

                    # Save to MongoDB
                    checkout_id = await save_transaction(db, result)

                    print(f"    Status: {result.get('status')}")
                    print(f"    Settled: {settled} | Rejected: {rejected} | Total: ${total_usd:,.2f}")
                    print(f"    Certificates: {certs} | Saved as: {checkout_id}")
                else:
                    print(f"    ERROR: HTTP {resp.status_code}")

            except Exception as e:
                print(f"    ERROR: {str(e)[:80]}")
                print("    Make sure AI Inspector is running on port 8000")

    # ── Create indexes ───────────────────────────────────────────────────
    print("\n--- Creating indexes ---")

    await db["orders"].create_index("checkout_id", unique=True)
    await db["orders"].create_index("buyer_wallet")
    await db["orders"].create_index("status")
    await db["orders"].create_index("created_at")

    await db["transactions"].create_index("transaction_id", unique=True)
    await db["transactions"].create_index("checkout_id")
    await db["transactions"].create_index("buyer_wallet")
    await db["transactions"].create_index("asset_id")
    await db["transactions"].create_index("status")

    await db["certificates"].create_index("certificate_id", unique=True)
    await db["certificates"].create_index("transaction_id")
    await db["certificates"].create_index([("buyer.address", 1)])
    await db["certificates"].create_index([("seller.address", 1)])

    await db["failed_transactions"].create_index("checkout_id")
    await db["failed_transactions"].create_index("buyer_wallet")

    print("  Indexes created on orders, transactions, certificates, failed_transactions")

    # ── Summary ──────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("TRANSACTION SEED COMPLETE!")
    print("=" * 60)

    for coll_name in ["orders", "transactions", "certificates", "failed_transactions"]:
        count = await db[coll_name].count_documents({})
        print(f"  {coll_name}: {count} documents")

    # Show sample queries
    print("\n--- Sample queries you can run ---")

    # Latest orders
    order = await db["orders"].find_one({"status": "success"}, sort=[("created_at", -1)])
    if order:
        print(f"\n  Latest successful order: {order['checkout_id']}")
        print(f"    Buyer: {order['buyer_wallet']}")
        print(f"    Items: {order['processed_count']} settled, {order['failed_count']} failed")
        print(f"    Total: ${order['summary'].get('total_usd', 0):,.2f}")

    # Kunal's transactions
    kunal_count = await db["transactions"].count_documents({"buyer_wallet": "bc1q_kunal_investor"})
    print(f"\n  Kunal's total transactions: {kunal_count}")

    # All certificates
    cert_count = await db["certificates"].count_documents({})
    print(f"  Total certificates stored: {cert_count}")

    # Failed transactions
    fail_count = await db["failed_transactions"].count_documents({})
    print(f"  Failed transactions: {fail_count}")

    print(f"\nAll transaction data is now in MongoDB Atlas.")
    print(f"Query from your backend: db.transactions.find({{buyer_wallet: 'bc1q_kunal_investor'}})")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed())