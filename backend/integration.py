"""
Integration Router
Add these endpoints to the teammate's backend (port 8001).
Connects MongoDB backend ↔ AI Inspector (port 8000) ↔ Loyalty Points.

Drop this file into backend/routers/integration.py
Then add to backend/main.py:
    from routers.integration import router as integration_router
    app.include_router(integration_router)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from ai_inspector_client import (
    inspect_company_listing,
    inspect_peer_listing,
    process_checkout,
    get_transaction_quote,
    mint_tokens,
    transfer_tokens,
    get_ownership_proof,
    verify_ownership,
    get_token_balance,
    get_all_assets,
    add_certificate_to_batch,
    anchor_merkle_batch,
    verify_merkle_proof,
    get_startups,
    get_peers,
    get_platform_stats,
    get_inspector_health,
)
from loyalty import (
    award_points,
    record_daily_login,
    get_user_loyalty,
    get_points_history,
    get_leaderboard,
    get_fee_discount,
)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════════════
# AI INSPECTOR INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

# ── Listing Inspection ───────────────────────────────────────────────────────

class CompanyListingRequest(BaseModel):
    listing_id: str = "auto"
    asking_price: float
    company_name: str
    sector: str = ""
    token_price_usd: float = 0
    quantity: int = 0
    seller_address: str = ""
    runway_months: float = 0
    revenue_growth_yoy_pct: float = 0
    churn_rate_pct: float = 0
    gross_margin_pct: float = 0
    cash_on_hand_usd: float = 0
    monthly_burn_rate_usd: float = 0
    has_lead_investor: bool = False
    lead_investor: str = "N/A"
    funding_efficiency_ratio: float = 0
    team_size: int = 0
    nps_score: int = 0
    market_risk_score: int = 50
    regulatory_risk_score: int = 50

    class Config:
        extra = "allow"


class PeerListingRequest(BaseModel):
    listing_id: str = "auto"
    borrower_name: str = ""
    credit_score: int = 500
    default_probability_pct: float = 50
    debt_to_income_ratio_pct: float = 0
    employment_status: str = "Unknown"
    years_employed: float = 0
    annual_income_usd: float = 0
    interest_rate_offered_pct: float = 15
    collateral_provided: bool = False
    collateral_type: str = "None"
    verified_identity: bool = False
    verified_income: bool = False

    class Config:
        extra = "allow"


@router.post("/integration/inspect/company", tags=["Inspector"])
async def inspect_company(req: CompanyListingRequest):
    """Validate a company listing through the AI Inspector"""
    result = await inspect_company_listing(req.dict())

    # Award loyalty points for listing
    if result.get("decision") == "approved":
        award_points(req.seller_address or "unknown", "listing_approved",
                     description=f"Listing approved: {req.company_name}")
    award_points(req.seller_address or "unknown", "list_shares",
                 description=f"Listed {req.quantity} shares of {req.company_name}")

    return result


@router.post("/integration/inspect/peer", tags=["Inspector"])
async def inspect_peer(req: PeerListingRequest):
    """Validate a peer listing through the AI Inspector"""
    result = await inspect_peer_listing(req.dict())
    return result


# ── Checkout with Loyalty Points ─────────────────────────────────────────────

class CartItem(BaseModel):
    asset_id: str
    quantity: int = 1


class CheckoutRequest(BaseModel):
    buyer_wallet: str
    cart: List[CartItem]


@router.post("/integration/checkout", tags=["Checkout"])
async def checkout_with_loyalty(req: CheckoutRequest):
    """
    Process cart through Lightning pipeline AND award loyalty points.
    This is the main checkout endpoint that the frontend calls.
    """
    # Get fee discount based on loyalty tier
    discount = get_fee_discount(req.buyer_wallet)

    # Process through AI Inspector's Lightning pipeline
    cart_items = [{"asset_id": item.asset_id, "quantity": item.quantity} for item in req.cart]
    result = await process_checkout(req.buyer_wallet, cart_items)

    if result.get("status") == "failed" or "error" in result:
        return result

    # Award loyalty points for each settled item
    loyalty_earned = []
    total_usd = result.get("summary", {}).get("total_usd", 0)

    if result.get("summary", {}).get("settled", 0) > 0:
        # Check if first purchase
        user_loyalty = get_user_loyalty(req.buyer_wallet)
        is_first = user_loyalty["stats"]["total_purchases"] == 0

        if is_first:
            pts = award_points(req.buyer_wallet, "first_purchase", amount_usd=total_usd,
                              description="First purchase on EquiChain!")
            loyalty_earned.append(pts)

            # First Lightning payment achievement
            pts2 = award_points(req.buyer_wallet, "first_lightning",
                               description="First Lightning Network payment!")
            loyalty_earned.append(pts2)

        # Points for each purchase
        for item in result.get("processed", []):
            item_usd = item.get("total_usd", 0)
            pts = award_points(req.buyer_wallet, "purchase", amount_usd=item_usd,
                              description=f"Bought {item.get('quantity', 0)} shares of {item.get('asset_name', 'Unknown')}")
            loyalty_earned.append(pts)

    # Get updated loyalty profile
    updated_loyalty = get_user_loyalty(req.buyer_wallet)

    # Add loyalty data to result
    result["loyalty"] = {
        "points_earned_this_checkout": sum(p["points_awarded"] for p in loyalty_earned),
        "total_points": updated_loyalty["total_points"],
        "tier": updated_loyalty["tier"],
        "streak": updated_loyalty["streak"],
        "fee_discount_applied_pct": discount["fee_discount_pct"],
        "new_achievements": [
            a for a in updated_loyalty["achievements"]
            if a["earned_at"] > (result.get("processed", [{}])[0].get("pipeline_stages", [{}])[0].get("timestamp", "") if result.get("processed") else "")
        ],
        "points_breakdown": loyalty_earned,
    }

    return result


@router.post("/integration/quote", tags=["Checkout"])
async def get_quote(asset_id: str, buyer_wallet: str, quantity: int = 1):
    """Get a price quote with loyalty discount applied"""
    quote = await get_transaction_quote(asset_id, buyer_wallet, quantity)
    discount = get_fee_discount(buyer_wallet)

    quote["loyalty_discount"] = {
        "tier": discount["tier"],
        "fee_discount_pct": discount["fee_discount_pct"],
        "total_points": discount["total_points"],
    }

    return quote


# ══════════════════════════════════════════════════════════════════════════════
# TAPROOT ASSETS
# ══════════════════════════════════════════════════════════════════════════════

class MintRequest(BaseModel):
    asset_name: str
    asset_type: str = "company_stock"
    issuer_address: str
    total_supply: int
    metadata: dict = {}


class TransferRequest(BaseModel):
    asset_id: str
    from_address: str
    to_address: str
    quantity: int


@router.post("/integration/taproot/mint", tags=["Taproot"])
async def mint(req: MintRequest):
    """Mint Taproot Asset tokens"""
    result = await mint_tokens(req.asset_name, req.asset_type, req.issuer_address, req.total_supply, req.metadata)
    return result


@router.post("/integration/taproot/transfer", tags=["Taproot"])
async def transfer(req: TransferRequest):
    """Transfer tokens"""
    result = await transfer_tokens(req.asset_id, req.from_address, req.to_address, req.quantity)
    return result


@router.get("/integration/taproot/proof/{asset_id}/{owner_address}", tags=["Taproot"])
async def proof(asset_id: str, owner_address: str):
    """Get ownership proof"""
    return await get_ownership_proof(asset_id, owner_address)


@router.get("/integration/taproot/verify/{asset_id}/{owner_address}/{quantity}", tags=["Taproot"])
async def verify(asset_id: str, owner_address: str, quantity: int):
    """Verify ownership"""
    return await verify_ownership(asset_id, owner_address, quantity)


@router.get("/integration/taproot/balance/{asset_id}/{owner_address}", tags=["Taproot"])
async def balance(asset_id: str, owner_address: str):
    """Check balance"""
    return await get_token_balance(asset_id, owner_address)


@router.get("/integration/taproot/assets", tags=["Taproot"])
async def assets():
    """List all minted assets"""
    return await get_all_assets()


# ══════════════════════════════════════════════════════════════════════════════
# MERKLE ANCHORING
# ══════════════════════════════════════════════════════════════════════════════

class CertificateRequest(BaseModel):
    listing_id: str
    certificate_data: str


class VerifyRequest(BaseModel):
    leaf_hash: str
    proof: list
    merkle_root: str


@router.post("/integration/merkle/add", tags=["Merkle"])
async def add_cert(req: CertificateRequest):
    """Add certificate to Merkle batch"""
    return await add_certificate_to_batch(req.listing_id, req.certificate_data)


@router.post("/integration/merkle/anchor", tags=["Merkle"])
async def anchor():
    """Anchor Merkle batch — submit root to Ethereum"""
    result = await anchor_merkle_batch()
    return result


@router.post("/integration/merkle/verify", tags=["Merkle"])
async def verify_proof(req: VerifyRequest):
    """Verify a Merkle proof"""
    return await verify_merkle_proof(req.leaf_hash, req.proof, req.merkle_root)


# ══════════════════════════════════════════════════════════════════════════════
# LOYALTY POINTS
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/loyalty/login", tags=["Loyalty"])
async def loyalty_login(wallet: str):
    """Record daily login and get streak info"""
    result = record_daily_login(wallet)
    return result


@router.get("/loyalty/{wallet}", tags=["Loyalty"])
async def loyalty_profile(wallet: str):
    """Get full loyalty profile — tier, points, streak, achievements"""
    return get_user_loyalty(wallet)


@router.get("/loyalty/{wallet}/history", tags=["Loyalty"])
async def loyalty_history(wallet: str, limit: int = 50):
    """Get points history"""
    return get_points_history(wallet, limit)


@router.get("/loyalty/{wallet}/discount", tags=["Loyalty"])
async def loyalty_discount(wallet: str):
    """Get fee discount based on loyalty tier"""
    return get_fee_discount(wallet)


@router.get("/loyalty/board/top", tags=["Loyalty"])
async def leaderboard(limit: int = 20):
    """Get loyalty leaderboard"""
    return get_leaderboard(limit)


# ══════════════════════════════════════════════════════════════════════════════
# DATA BROWSING (proxied from AI Inspector)
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/integration/startups", tags=["Data"])
async def startups(sector: Optional[str] = None, risk_tier: Optional[str] = None, limit: int = 50):
    """Browse startups with AI risk scores"""
    params = {"limit": limit}
    if sector:
        params["sector"] = sector
    if risk_tier:
        params["risk_tier"] = risk_tier
    return await get_startups(params)


@router.get("/integration/peers", tags=["Data"])
async def peers(min_score: int = 0, limit: int = 50):
    """Browse P2P listings with AI risk scores"""
    return await get_peers({"min_score": min_score, "limit": limit})


@router.get("/integration/stats", tags=["Data"])
async def stats():
    """Platform-wide risk statistics"""
    return await get_platform_stats()


@router.get("/integration/health", tags=["Health"])
async def inspector_health():
    """Check if AI Inspector is running"""
    return await get_inspector_health()