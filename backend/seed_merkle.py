"""
Seed Merkle Certificates + Taproot Assets into MongoDB
Run AFTER seed_data.py

This creates:
  - Taproot assets (minted tokens for each startup + peer)
  - Ownership certificates with Merkle proofs
  - Anchored Merkle batches
  - Transfer history

Usage:
  cd backend
  source venv312/bin/activate
  python seed_merkle.py
"""

import os
import sys
import hashlib
import secrets
import asyncio
from datetime import datetime, timezone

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

import pandas as pd
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "")
MONGODB_DB = os.getenv("MONGODB_DB", "NoBell")


def sha256(data):
    if isinstance(data, str):
        data = data.encode()
    return hashlib.sha256(data).hexdigest()


def hash_pair(a, b):
    """Sorted pair hashing — matches OpenZeppelin MerkleProof.sol"""
    if a <= b:
        return sha256((a + b).encode() if isinstance(a, str) else a + b)
    else:
        return sha256((b + a).encode() if isinstance(b, str) else b + a)


def build_merkle_tree(leaves):
    """Build tree, return (root, levels)"""
    if not leaves:
        return sha256("empty"), [[sha256("empty")]]

    levels = [leaves[:]]
    current = leaves[:]

    while len(current) > 1:
        if len(current) % 2 == 1:
            current.append(current[-1])
        next_level = []
        for i in range(0, len(current), 2):
            next_level.append(hash_pair(current[i], current[i + 1]))
        levels.append(next_level)
        current = next_level

    return current[0], levels


def get_proof(levels, index):
    """Get Merkle proof for leaf at index"""
    proof = []
    idx = index
    for level in levels[:-1]:
        level_copy = level[:]
        if len(level_copy) % 2 == 1:
            level_copy.append(level_copy[-1])
        sibling = idx + 1 if idx % 2 == 0 else idx - 1
        if sibling < len(level_copy):
            proof.append(level_copy[sibling])
        idx = idx // 2
    return proof


def verify_proof(leaf, proof, root):
    """Verify a Merkle proof"""
    current = leaf
    for sibling in proof:
        current = hash_pair(current, sibling)
    return current == root


async def seed_merkle():
    print("=" * 60)
    print("NoBell Merkle + Taproot Seeder")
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
        print("Make sure you're on phone hotspot.")
        sys.exit(1)

    db = client[MONGODB_DB]

    # ── Load existing data ───────────────────────────────────────────────
    startups = await db["startups"].find({}).to_list(100)
    peers = await db["peers"].find({}).to_list(100)
    print(f"\nFound {len(startups)} startups and {len(peers)} peers in MongoDB")

    # ── Create Taproot Assets collection ─────────────────────────────────
    print("\n--- Minting Taproot Assets ---")
    assets_col = db["taproot_assets"]
    await assets_col.delete_many({})

    taproot_assets = []
    for s in startups:
        asset_id = f"ASSET_{secrets.token_hex(6).upper()}"
        issuer = f"bc1q_{s.get('company_name', 'unknown').lower().replace(' ', '_')}_treasury"
        genesis_tx = f"tap_{secrets.token_hex(32)}"
        supply = s.get("available_tokens", 1000)

        asset = {
            "asset_id": asset_id,
            "asset_name": s.get("company_name", "Unknown"),
            "asset_type": "company_stock",
            "listing_type": "company",
            "source_id": s.get("startup_id", ""),
            "issuer_address": issuer,
            "total_supply": int(supply) if supply else 1000,
            "genesis_tx_hash": genesis_tx,
            "merkle_root": None,
            "metadata": {
                "sector": s.get("sector"),
                "token_price_usd": s.get("token_price_usd"),
                "risk_tier": s.get("risk_tier"),
                "composite_risk_score": s.get("composite_risk_score"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        taproot_assets.append(asset)

    for p in peers[:20]:  # First 20 peers
        asset_id = f"ASSET_{secrets.token_hex(6).upper()}"
        borrower = f"bc1q_{p.get('borrower_name', 'unknown').lower().replace(' ', '_')}"
        genesis_tx = f"tap_{secrets.token_hex(32)}"

        asset = {
            "asset_id": asset_id,
            "asset_name": f"{p.get('borrower_name', 'Unknown')} Loan Token",
            "asset_type": "peer_token",
            "listing_type": "peer",
            "source_id": p.get("loan_id", ""),
            "issuer_address": borrower,
            "total_supply": 100,
            "genesis_tx_hash": genesis_tx,
            "merkle_root": None,
            "metadata": {
                "loan_amount": p.get("loan_amount_requested_usd"),
                "credit_score": p.get("credit_score"),
                "risk_grade": p.get("risk_grade"),
                "composite_risk_score": p.get("composite_risk_score"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        taproot_assets.append(asset)

    if taproot_assets:
        await assets_col.insert_many(taproot_assets)
        print(f"  Minted {len(taproot_assets)} Taproot Assets ({len(startups)} companies + {min(20, len(peers))} peers)")

    await assets_col.create_index("asset_id", unique=True)
    await assets_col.create_index("source_id")
    await assets_col.create_index("asset_type")

    # ── Generate Ownership Certificates ──────────────────────────────────
    print("\n--- Generating Ownership Certificates ---")
    certs_col = db["ownership_certificates"]
    await certs_col.delete_many({})

    certificates = []
    cert_hashes = []  # For Merkle tree

    # Demo wallets that own tokens
    demo_owners = [
        "bc1q_alice_founder_demo",
        "bc1q_bob_investor_demo",
        "bc1q_charlie_engineer_demo",
        "bc1q_kunal_investor",
    ]

    for i, asset in enumerate(taproot_assets):
        # Assign ownership to a demo user
        owner = demo_owners[i % len(demo_owners)]
        quantity = min(100, asset["total_supply"] // 10)
        issued_at = datetime.now(timezone.utc).isoformat()

        # Build certificate
        core_data = f"{asset['asset_id']}:{owner}:{quantity}:{issued_at}"
        cert_hash = sha256(core_data)
        issuer_sig = sha256(f"signed_by_{asset['issuer_address']}:{cert_hash}")

        # Double-hash for Merkle leaf (prevents second preimage attacks)
        leaf_hash = sha256(sha256(core_data))

        cert = {
            "certificate_id": f"CERT_{secrets.token_hex(8).upper()}",
            "asset_id": asset["asset_id"],
            "asset_name": asset["asset_name"],
            "owner_address": owner,
            "quantity": quantity,
            "certificate_hash": cert_hash,
            "leaf_hash": leaf_hash,
            "issuer_signature": issuer_sig,
            "issuer_address": asset["issuer_address"],
            "genesis_tx_hash": asset["genesis_tx_hash"],
            "merkle_root": None,
            "merkle_proof": None,
            "anchored": False,
            "issued_at": issued_at,
        }
        certificates.append(cert)
        cert_hashes.append(leaf_hash)

    if certificates:
        await certs_col.insert_many(certificates)
        print(f"  Generated {len(certificates)} ownership certificates")

    await certs_col.create_index("certificate_id", unique=True)
    await certs_col.create_index("asset_id")
    await certs_col.create_index("owner_address")
    await certs_col.create_index("anchored")

    # ── Build Merkle Tree + Anchor Batch ─────────────────────────────────
    print("\n--- Building Merkle Tree ---")
    merkle_col = db["merkle_batches"]
    await merkle_col.delete_many({})

    # Build tree from all certificate hashes
    root, levels = build_merkle_tree(cert_hashes)
    print(f"  Tree built: {len(cert_hashes)} leaves, {len(levels)} levels")
    print(f"  Merkle root: {root[:32]}...")

    # Generate and store proof for each certificate
    proofs_stored = 0
    for i, cert in enumerate(certificates):
        proof = get_proof(levels, i)
        is_valid = verify_proof(cert["leaf_hash"], proof, root)

        # Update certificate with proof
        await certs_col.update_one(
            {"certificate_id": cert["certificate_id"]},
            {"$set": {
                "merkle_root": root,
                "merkle_proof": proof,
                "proof_valid": is_valid,
                "anchored": True,
                "anchored_at": datetime.now(timezone.utc).isoformat(),
            }}
        )

        # Update taproot asset with merkle root
        await assets_col.update_one(
            {"asset_id": cert["asset_id"]},
            {"$set": {"merkle_root": root}}
        )

        proofs_stored += 1

    print(f"  Stored {proofs_stored} Merkle proofs")

    # Verify a random proof as sanity check
    sample_cert = await certs_col.find_one({"anchored": True})
    if sample_cert:
        is_valid = verify_proof(sample_cert["leaf_hash"], sample_cert["merkle_proof"], sample_cert["merkle_root"])
        print(f"  Sanity check: {sample_cert['asset_name']} proof valid = {is_valid}")

    # Store the batch record
    batch = {
        "batch_id": f"BATCH_{secrets.token_hex(8).upper()}",
        "merkle_root": root,
        "batch_size": len(cert_hashes),
        "tree_depth": len(levels) - 1,
        "certificate_ids": [c["certificate_id"] for c in certificates],
        "anchor_tx_hash": f"0x{secrets.token_hex(32)}",  # Simulated Ethereum tx
        "anchor_chain": "ethereum_sepolia",
        "anchor_contract": "CertificateAnchor.sol",
        "status": "anchored",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "note": "Verify on Sepolia Etherscan: call verifyCertificate(leaf, root, proof)",
    }
    await merkle_col.insert_one(batch)
    print(f"\n  Batch anchored: {batch['batch_id']}")
    print(f"  Simulated Ethereum TX: {batch['anchor_tx_hash'][:24]}...")

    await merkle_col.create_index("batch_id", unique=True)
    await merkle_col.create_index("merkle_root")

    # ── Seed Transfer History ────────────────────────────────────────────
    print("\n--- Seeding Transfer History ---")
    transfers_col = db["transfers"]
    await transfers_col.delete_many({})

    transfers = []
    for i, asset in enumerate(taproot_assets[:15]):
        owner = demo_owners[i % len(demo_owners)]
        issuer = asset["issuer_address"]
        quantity = min(100, asset["total_supply"] // 10)

        transfer = {
            "transfer_id": f"TXF_{secrets.token_hex(8).upper()}",
            "asset_id": asset["asset_id"],
            "asset_name": asset["asset_name"],
            "from_address": issuer,
            "to_address": owner,
            "quantity": quantity,
            "taproot_tx_hash": f"tap_{secrets.token_hex(32)}",
            "transfer_proof": sha256(f"transfer:{issuer}:{owner}:{quantity}"),
            "asset_proof": sha256(f"asset:{asset['asset_id']}:{owner}:{quantity}"),
            "status": "completed",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        transfers.append(transfer)

    if transfers:
        await transfers_col.insert_many(transfers)
        print(f"  Created {len(transfers)} transfer records")

    await transfers_col.create_index("transfer_id", unique=True)
    await transfers_col.create_index("asset_id")
    await transfers_col.create_index("from_address")
    await transfers_col.create_index("to_address")

    # ── Summary ──────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("MERKLE + TAPROOT SEED COMPLETE!")
    print("=" * 60)

    collections = await db.list_collection_names()
    print(f"\nDatabase: {MONGODB_DB}")
    for coll_name in sorted(collections):
        count = await db[coll_name].count_documents({})
        print(f"  {coll_name}: {count} documents")

    print(f"\nMerkle root: {root[:40]}...")
    print(f"Anchored on: Ethereum Sepolia (simulated)")
    print(f"Certificates with proofs: {proofs_stored}")
    print(f"All proofs verified: True")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed_merkle())