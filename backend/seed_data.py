"""
MongoDB Data Seeder for NoBell
Reads startup + P2P data from CSV/Excel and pushes to MongoDB Atlas.

Usage:
  cd backend
  source venv312/bin/activate
  python seed_data.py

Make sure:
  1. You're on phone hotspot (not campus WiFi)
  2. Your .env has the correct MONGODB_URL
  3. pip install pandas openpyxl is done
"""

import os
import sys
import json
import asyncio
from datetime import datetime, timezone
 

# ── SSL patch (same as db.py) ────────────────────────────────────────────────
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

# ── Imports ──────────────────────────────────────────────────────────────────
import pandas as pd
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "")
MONGODB_DB = os.getenv("MONGODB_DB", "NoBell")

if not MONGODB_URL:
    print("ERROR: MONGODB_URL not found in .env")
    sys.exit(1)

# ── Data file paths (try multiple locations) ─────────────────────────────────
DATA_DIRS = [
    "ai_inspector/data/",
    "data/",
    "../data/",
    ".",
]

def find_file(filename):
    for d in DATA_DIRS:
        path = os.path.join(d, filename)
        if os.path.exists(path):
            return path
    return None

def load_data(base_name):
    """Try CSV first, then Excel, then JSON"""
    for ext, loader in [(".csv", pd.read_csv), (".xlsx", pd.read_excel), (".json", pd.read_json)]:
        path = find_file(base_name + ext)
        if path:
            print(f"  Found: {path}")
            df = loader(path)
            return df
    return None


def clean_record(record):
    """Clean a single record for MongoDB insertion"""
    cleaned = {}
    for key, value in record.items():
        # Convert numpy types to Python native
        if pd.isna(value):
            cleaned[key] = None
        elif isinstance(value, (int,)):
            cleaned[key] = int(value)
        elif isinstance(value, (float,)):
            cleaned[key] = float(value)
        elif isinstance(value, bool):
            cleaned[key] = bool(value)
        elif isinstance(value, str):
            # Convert string booleans
            if value.lower() == "true":
                cleaned[key] = True
            elif value.lower() == "false":
                cleaned[key] = False
            else:
                cleaned[key] = value
        else:
            cleaned[key] = str(value)

    cleaned["imported_at"] = datetime.now(timezone.utc).isoformat()
    return cleaned


async def seed():
    print("=" * 60)
    print("NoBell MongoDB Data Seeder")
    print("=" * 60)
    print(f"\nConnecting to: {MONGODB_URL[:40]}...")

    try:
        client = AsyncIOMotorClient(
            MONGODB_URL,
            maxPoolSize=10,
            tlsCAFile=certifi.where() if 'certifi' in dir() else None,
            serverSelectionTimeoutMS=15000,
        )
        # Test connection
        await client.admin.command("ping")
        print("Connected to MongoDB Atlas!")
    except Exception as e:
        print(f"ERROR: Cannot connect to MongoDB: {e}")
        print("Make sure you're on phone hotspot, not campus WiFi.")
        sys.exit(1)

    db = client[MONGODB_DB]

    # ── Seed Startups ────────────────────────────────────────────────────
    print("\n--- Seeding Startups ---")
    startup_df = load_data("startup_risk_data_50")

    if startup_df is not None:
        collection = db["startups"]

        # Clear existing data
        deleted = await collection.delete_many({})
        print(f"  Cleared {deleted.deleted_count} existing startup records")

        # Insert new data
        records = []
        for _, row in startup_df.iterrows():
            record = clean_record(row.to_dict())
            record["listing_type"] = "company"
            record["status"] = "active"
            records.append(record)

        if records:
            result = await collection.insert_many(records)
            print(f"  Inserted {len(result.inserted_ids)} startups")

            # Create indexes
            await collection.create_index("startup_id", unique=True)
            await collection.create_index("sector")
            await collection.create_index("risk_tier")
            await collection.create_index("composite_risk_score")
            await collection.create_index("status")
            print("  Created indexes on startup_id, sector, risk_tier, composite_risk_score, status")
    else:
        print("  WARNING: startup_risk_data_50 not found")

    # ── Seed P2P Lending ─────────────────────────────────────────────────
    print("\n--- Seeding P2P Lending ---")
    p2p_df = load_data("p2p_lending_data_50")

    if p2p_df is not None:
        collection = db["peers"]

        deleted = await collection.delete_many({})
        print(f"  Cleared {deleted.deleted_count} existing peer records")

        records = []
        for _, row in p2p_df.iterrows():
            record = clean_record(row.to_dict())
            record["listing_type"] = "peer"
            record["status"] = "active"
            records.append(record)

        if records:
            result = await collection.insert_many(records)
            print(f"  Inserted {len(result.inserted_ids)} peer listings")

            await collection.create_index("loan_id", unique=True)
            await collection.create_index("risk_grade")
            await collection.create_index("credit_score")
            await collection.create_index("composite_risk_score")
            await collection.create_index("status")
            print("  Created indexes on loan_id, risk_grade, credit_score, composite_risk_score, status")
    else:
        print("  WARNING: p2p_lending_data_50 not found")

    # ── Seed Demo Users ──────────────────────────────────────────────────
    print("\n--- Seeding Demo Users ---")
    users_collection = db["users"]

    demo_users = [
        {
            "wallet_address": "bc1q_alice_founder_demo",
            "display_name": "Alice (Founder)",
            "role": "startup",
            "demo": True,
            "loyalty_points": 0,
            "loyalty_tier": "Bronze",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "wallet_address": "bc1q_bob_investor_demo",
            "display_name": "Bob (Investor)",
            "role": "individual",
            "demo": True,
            "loyalty_points": 0,
            "loyalty_tier": "Bronze",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "wallet_address": "bc1q_charlie_engineer_demo",
            "display_name": "Charlie (Engineer)",
            "role": "individual",
            "demo": True,
            "loyalty_points": 0,
            "loyalty_tier": "Bronze",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "wallet_address": "bc1q_kunal_investor",
            "display_name": "Kunal (Investor)",
            "role": "individual",
            "demo": False,
            "loyalty_points": 0,
            "loyalty_tier": "Bronze",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        {
            "wallet_address": "bc1q_inspector_demo",
            "display_name": "Inspector",
            "role": "inspector",
            "demo": True,
            "loyalty_points": 0,
            "loyalty_tier": "Bronze",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    ]

    # Upsert demo users
    for user in demo_users:
        await users_collection.update_one(
            {"wallet_address": user["wallet_address"]},
            {"$set": user},
            upsert=True,
        )
    print(f"  Upserted {len(demo_users)} demo users")

    await users_collection.create_index("wallet_address", unique=True)
    await users_collection.create_index("role")
    print("  Created indexes on wallet_address, role")

    # ── Seed Loyalty Points Collection ───────────────────────────────────
    print("\n--- Setting up Loyalty Collection ---")
    loyalty_collection = db["loyalty"]

    # Create loyalty entries for demo users
    for user in demo_users:
        await loyalty_collection.update_one(
            {"wallet_address": user["wallet_address"]},
            {"$set": {
                "wallet_address": user["wallet_address"],
                "total_points": 0,
                "tier": "Bronze",
                "tier_color": "#CD7F32",
                "fee_discount_pct": 0,
                "streak_days": 0,
                "total_purchases": 0,
                "total_sales": 0,
                "total_volume_usd": 0,
                "achievements": [],
                "history": [],
                "created_at": datetime.now(timezone.utc).isoformat(),
            }},
            upsert=True,
        )
    print(f"  Created loyalty entries for {len(demo_users)} users")

    await loyalty_collection.create_index("wallet_address", unique=True)
    await loyalty_collection.create_index("total_points")
    await loyalty_collection.create_index("tier")

    # ── Create Orders Collection ─────────────────────────────────────────
    print("\n--- Setting up Orders Collection ---")
    orders_collection = db["orders"]
    await orders_collection.create_index("buyer_wallet")
    await orders_collection.create_index("status")
    await orders_collection.create_index("created_at")
    print("  Created indexes on orders collection")

    # ── Create Certificates Collection ───────────────────────────────────
    print("\n--- Setting up Certificates Collection ---")
    certs_collection = db["certificates"]
    await certs_collection.create_index("certificate_id", unique=True)
    await certs_collection.create_index("transaction_id")
    await certs_collection.create_index("buyer_address")
    print("  Created indexes on certificates collection")

    # ── Create Cart Collection ───────────────────────────────────────────
    print("\n--- Setting up Cart Collection ---")
    cart_collection = db["carts"]
    await cart_collection.create_index("buyer_wallet", unique=True)
    print("  Created index on carts collection")

    # ── Summary ──────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("SEED COMPLETE!")
    print("=" * 60)

    # Count everything
    collections = await db.list_collection_names()
    print(f"\nDatabase: {MONGODB_DB}")
    print(f"Collections: {', '.join(sorted(collections))}")
    for coll_name in sorted(collections):
        count = await db[coll_name].count_documents({})
        print(f"  {coll_name}: {count} documents")

    print(f"\nYou can verify at: https://cloud.mongodb.com")
    print("Browse → NoBell database → see all collections")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed())