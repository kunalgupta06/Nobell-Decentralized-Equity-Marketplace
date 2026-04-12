"""
AI Inspector Integration Service
Connects the NoBell backend (MongoDB + FastAPI) with the AI Inspector service.

The AI Inspector runs on port 8000 (backend/ai_inspector/).
This service calls it from the main backend (port 8001).

Endpoints called:
  POST /inspect/company   — validate a startup listing
  POST /inspect/peer      — validate a peer listing
  POST /checkout           — process cart through Lightning pipeline
  POST /taproot/mint       — mint tokens
  POST /taproot/transfer   — transfer tokens
  GET  /taproot/proof/{id}/{addr} — get ownership proof
  POST /merkle/add-certificate   — add cert to Merkle batch
  POST /merkle/anchor-batch      — anchor batch on-chain
  POST /merkle/verify            — verify a proof
"""

import httpx
import os
from typing import Optional

AI_INSPECTOR_URL = os.getenv("AI_INSPECTOR_URL", "http://localhost:8000")

# Reusable async client
_client = None


def _get_client():
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=AI_INSPECTOR_URL, timeout=30.0)
    return _client


# ── Inspector Calls ──────────────────────────────────────────────────────────

async def inspect_company_listing(listing_data: dict) -> dict:
    """
    Call AI Inspector to validate a company/startup listing.
    Called when a startup creates a new listing.
    Returns risk score, recommendation, price assessment, flags.
    """
    client = _get_client()
    try:
        resp = await client.post("/inspect/company", json=listing_data)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e), "decision": "manual_review", "risk_score": 0}


async def inspect_peer_listing(listing_data: dict) -> dict:
    """
    Call AI Inspector to validate a peer/individual listing.
    Called when an individual creates a secondary listing.
    """
    client = _get_client()
    try:
        resp = await client.post("/inspect/peer", json=listing_data)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e), "decision": "manual_review", "risk_score": 0}


async def quick_price_check(asking_price: float, reference_price: float, risk_score: int = 50) -> dict:
    """Quick price validation without full inspection"""
    client = _get_client()
    try:
        resp = await client.post("/inspect/price", json={
            "asking_price": asking_price,
            "reference_price": reference_price,
            "risk_score": risk_score,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


# ── Checkout / Lightning ─────────────────────────────────────────────────────

async def process_checkout(buyer_wallet: str, cart_items: list) -> dict:
    """
    Send cart to AI Inspector's Lightning checkout pipeline.
    Each item: {"asset_id": "STP-001", "quantity": 10}

    Returns: invoice, settled items, rejected items, certificates.
    """
    client = _get_client()
    try:
        resp = await client.post("/checkout", json={
            "buyer_wallet": buyer_wallet,
            "cart": cart_items,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "failed"}


async def get_transaction_quote(asset_id: str, buyer_wallet: str, quantity: int) -> dict:
    """Get a price quote without executing the transaction"""
    client = _get_client()
    try:
        resp = await client.post("/transaction/quote", json={
            "asset_id": asset_id,
            "buyer_wallet": buyer_wallet,
            "quantity": quantity,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


# ── Taproot Assets ───────────────────────────────────────────────────────────

async def mint_tokens(asset_name: str, asset_type: str, issuer_address: str, total_supply: int, metadata: dict = None) -> dict:
    """Mint new Taproot Asset tokens"""
    client = _get_client()
    try:
        resp = await client.post("/taproot/mint", json={
            "asset_name": asset_name,
            "asset_type": asset_type,
            "issuer_address": issuer_address,
            "total_supply": total_supply,
            "metadata": metadata or {},
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def transfer_tokens(asset_id: str, from_address: str, to_address: str, quantity: int) -> dict:
    """Transfer tokens between wallets"""
    client = _get_client()
    try:
        resp = await client.post("/taproot/transfer", json={
            "asset_id": asset_id,
            "from_address": from_address,
            "to_address": to_address,
            "quantity": quantity,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_ownership_proof(asset_id: str, owner_address: str) -> dict:
    """Get ownership certificate + Merkle proof"""
    client = _get_client()
    try:
        resp = await client.get(f"/taproot/proof/{asset_id}/{owner_address}")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def verify_ownership(asset_id: str, owner_address: str, quantity: int) -> dict:
    """Verify ownership claim"""
    client = _get_client()
    try:
        resp = await client.get(f"/taproot/verify/{asset_id}/{owner_address}/{quantity}")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_token_balance(asset_id: str, owner_address: str) -> dict:
    """Check token balance"""
    client = _get_client()
    try:
        resp = await client.get(f"/taproot/balance/{asset_id}/{owner_address}")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_all_assets() -> dict:
    """List all minted Taproot Assets"""
    client = _get_client()
    try:
        resp = await client.get("/taproot/assets")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


# ── Merkle Anchoring ────────────────────────────────────────────────────────

async def add_certificate_to_batch(listing_id: str, certificate_data: str) -> dict:
    """Add a certificate to the Merkle batch"""
    client = _get_client()
    try:
        resp = await client.post("/merkle/add-certificate", json={
            "listing_id": listing_id,
            "certificate_data": certificate_data,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def anchor_merkle_batch() -> dict:
    """Build Merkle tree and return root for Ethereum anchoring"""
    client = _get_client()
    try:
        resp = await client.post("/merkle/anchor-batch")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def verify_merkle_proof(leaf_hash: str, proof: list, merkle_root: str) -> dict:
    """Verify a certificate's Merkle proof"""
    client = _get_client()
    try:
        resp = await client.post("/merkle/verify", json={
            "leaf_hash": leaf_hash,
            "proof": proof,
            "merkle_root": merkle_root,
        })
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


# ── Data Browsing ────────────────────────────────────────────────────────────

async def get_startups(params: dict = None) -> dict:
    """Get scored startups from AI Inspector"""
    client = _get_client()
    try:
        resp = await client.get("/data/startups", params=params or {})
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_peers(params: dict = None) -> dict:
    """Get scored peers from AI Inspector"""
    client = _get_client()
    try:
        resp = await client.get("/data/peers", params=params or {})
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_platform_stats() -> dict:
    """Get platform-wide risk stats"""
    client = _get_client()
    try:
        resp = await client.get("/data/stats")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


async def get_inspector_health() -> dict:
    """Check if AI Inspector is running"""
    client = _get_client()
    try:
        resp = await client.get("/health")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "offline"}