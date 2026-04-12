"""
Seed Wallet Demo Data
Deposits USD into demo wallets and runs sample transactions.

Usage:
  cd backend
  source venv312/bin/activate
  python seed_wallets.py
"""

import os
import sys
import asyncio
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


async def seed():
    print("=" * 60)
    print("NoBell Wallet Demo Seeder")
    print("=" * 60)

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
        sys.exit(1)

    db = client[MONGODB_DB]
    wallets = db["wallets"]
    transactions = db["wallet_transactions"]

    # Clear existing wallet data
    await wallets.delete_many({})
    await transactions.delete_many({})
    print("\nCleared existing wallet data")

    # ── Create wallets with deposits ─────────────────────────────────────
    demo_wallets = [
        {"address": "bc1q_kunal_investor", "name": "Kunal", "role": "investor", "deposit": 10000},
        {"address": "bc1q_alice_founder_demo", "name": "Alice", "role": "founder", "deposit": 5000},
        {"address": "bc1q_bob_investor_demo", "name": "Bob", "role": "investor", "deposit": 25000},
        {"address": "bc1q_charlie_engineer_demo", "name": "Charlie", "role": "engineer", "deposit": 3000},
        {"address": "bc1q_novamed_ai_treasury", "name": "NovaMed AI Treasury", "role": "company", "deposit": 0},
        {"address": "bc1q_greengrid_energy_treasury", "name": "GreenGrid Treasury", "role": "company", "deposit": 0},
    ]

    print("\n--- Creating Wallets + Deposits ---")
    for w in demo_wallets:
        now = datetime.now(timezone.utc).isoformat()
        await wallets.update_one(
            {"wallet_address": w["address"]},
            {"$set": {
                "wallet_address": w["address"],
                "display_name": w["name"],
                "role": w["role"],
                "balance_usd": w["deposit"],
                "total_deposited_usd": w["deposit"],
                "total_spent_usd": 0,
                "total_received_usd": 0,
                "transaction_count": 1 if w["deposit"] > 0 else 0,
                "created_at": now,
            }},
            upsert=True,
        )

        if w["deposit"] > 0:
            await transactions.insert_one({
                "wallet_address": w["address"],
                "type": "deposit",
                "amount_usd": w["deposit"],
                "balance_after": w["deposit"],
                "method": "demo_deposit",
                "note": f"Initial demo deposit: ${w['deposit']:,.2f}",
                "status": "completed",
                "timestamp": now,
            })

        status = f"${w['deposit']:>10,.2f}" if w["deposit"] > 0 else "  (company)"
        print(f"  {w['name']:30s} {w['address']:40s} {status}")

    # ── Run demo transactions ────────────────────────────────────────────
    print("\n--- Running Demo Transactions ---")

    sample_trades = [
        {
            "buyer": "bc1q_kunal_investor",
            "seller": "bc1q_novamed_ai_treasury",
            "amount": 39.10,
            "asset": "NovaMed AI",
            "qty": 10,
        },
        {
            "buyer": "bc1q_kunal_investor",
            "seller": "bc1q_greengrid_energy_treasury",
            "amount": 105.30,
            "asset": "GreenGrid Energy",
            "qty": 5,
        },
        {
            "buyer": "bc1q_bob_investor_demo",
            "seller": "bc1q_alice_founder_demo",
            "amount": 500.00,
            "asset": "NovaMed AI (Secondary)",
            "qty": 50,
        },
        {
            "buyer": "bc1q_bob_investor_demo",
            "seller": "bc1q_novamed_ai_treasury",
            "amount": 782.00,
            "asset": "NovaMed AI",
            "qty": 200,
        },
        {
            "buyer": "bc1q_charlie_engineer_demo",
            "seller": "bc1q_greengrid_energy_treasury",
            "amount": 210.60,
            "asset": "GreenGrid Energy",
            "qty": 10,
        },
    ]

    for trade in sample_trades:
        now = datetime.now(timezone.utc).isoformat()

        # Deduct from buyer
        buyer_result = await wallets.find_one_and_update(
            {"wallet_address": trade["buyer"], "balance_usd": {"$gte": trade["amount"]}},
            {"$inc": {
                "balance_usd": -trade["amount"],
                "total_spent_usd": trade["amount"],
                "transaction_count": 1,
            }},
            return_document=True,
        )

        if not buyer_result:
            print(f"  SKIP: {trade['buyer'][:20]}... insufficient balance for ${trade['amount']}")
            continue

        # Credit to seller
        await wallets.update_one(
            {"wallet_address": trade["seller"]},
            {
                "$inc": {
                    "balance_usd": trade["amount"],
                    "total_received_usd": trade["amount"],
                    "transaction_count": 1,
                },
                "$setOnInsert": {
                    "wallet_address": trade["seller"],
                    "total_deposited_usd": 0,
                    "total_spent_usd": 0,
                    "created_at": now,
                }
            },
            upsert=True,
        )

        # Log both sides
        await transactions.insert_many([
            {
                "wallet_address": trade["buyer"],
                "type": "purchase",
                "amount_usd": -trade["amount"],
                "balance_after": buyer_result["balance_usd"],
                "counterparty": trade["seller"],
                "asset_name": trade["asset"],
                "quantity": trade["qty"],
                "note": f"Bought {trade['qty']}x {trade['asset']}",
                "status": "completed",
                "timestamp": now,
            },
            {
                "wallet_address": trade["seller"],
                "type": "sale_credit",
                "amount_usd": trade["amount"],
                "counterparty": trade["buyer"],
                "asset_name": trade["asset"],
                "quantity": trade["qty"],
                "note": f"Sold {trade['qty']}x {trade['asset']}",
                "status": "completed",
                "timestamp": now,
            },
        ])

        print(f"  {trade['buyer'][:20]:>20}... → ${trade['amount']:>10,.2f} → {trade['seller'][:20]}... ({trade['qty']}x {trade['asset']})")

    # ── Final balances ───────────────────────────────────────────────────
    print("\n--- Final Wallet Balances ---")
    all_wallets = await wallets.find({}).sort("balance_usd", -1).to_list(100)
    for w in all_wallets:
        name = w.get("display_name", w["wallet_address"][:20])
        bal = w.get("balance_usd", 0)
        spent = w.get("total_spent_usd", 0)
        received = w.get("total_received_usd", 0)
        print(f"  {name:30s} Balance: ${bal:>10,.2f}  |  Spent: ${spent:>10,.2f}  |  Received: ${received:>10,.2f}")

    tx_count = await transactions.count_documents({})

    # Create indexes
    await wallets.create_index("wallet_address", unique=True)
    await transactions.create_index("wallet_address")
    await transactions.create_index("type")
    await transactions.create_index("timestamp")

    print(f"\n{'=' * 60}")
    print(f"WALLET SEED COMPLETE!")
    print(f"{'=' * 60}")
    print(f"  Wallets: {len(all_wallets)}")
    print(f"  Transactions: {tx_count}")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed())