"""
AI Inspector — FastAPI Server
Risk analysis and price validation for the Decentralized Equity Marketplace.

Endpoints:
  POST /inspect/company      — Full inspection of a company listing
  POST /inspect/peer         — Full inspection of a peer listing
  POST /inspect/price        — Quick price validation
  POST /inspect/batch        — Batch inspect multiple listings
  GET  /data/startups        — Browse scored startup data
  GET  /data/peers           — Browse scored peer data
  GET  /data/stats           — Aggregate platform risk stats
  GET  /health               — Health check
"""

import os
import pandas as pd
from pathlib import Path
from typing import List, Optional
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from models.company_scorer import score_company, batch_score_companies
from models.peer_scorer import score_peer, batch_score_peers
from services.inspector import inspect_company, inspect_peer
from services.price_validator import validate_price, validate_batch_prices
from services.explainer import generate_explanation
from services.security import (
    security_router,
    rate_limit_middleware,
    log_audit,
    secure_response,
    get_security_status,
)
from fastapi import Request



load_dotenv()

# ── Data loading ─────────────────────────────────────────────────────────────
STARTUP_PATH = Path(os.getenv("STARTUP_DATA_PATH", "data/startup_risk_data_50.csv"))
P2P_PATH = Path(os.getenv("P2P_DATA_PATH", "data/p2p_lending_data_50.csv"))
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


startup_df: pd.DataFrame = pd.DataFrame()
p2p_df: pd.DataFrame = pd.DataFrame()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load datasets on startup"""
    global startup_df, p2p_df
    if STARTUP_PATH.exists():
        startup_df = pd.read_csv(STARTUP_PATH)
        print(f"Loaded {len(startup_df)} startups from {STARTUP_PATH}")
    else:
        print(f"WARNING: Startup data not found at {STARTUP_PATH}")

    if P2P_PATH.exists():
        p2p_df = pd.read_csv(P2P_PATH)
        print(f"Loaded {len(p2p_df)} P2P records from {P2P_PATH}")
    else:
        print(f"WARNING: P2P data not found at {P2P_PATH}")

    yield


app = FastAPI(
    title="EquiChain AI Inspector",
    description="Risk analysis and price validation for tokenized equity marketplace",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(security_router)
@app.middleware("http")
async def security_middleware(request: Request, call_next):
    if request.url.path in ["/docs", "/openapi.json", "/health", "/redoc"]:
        response = await call_next(request)
        return response

    await rate_limit_middleware(request)
    log_audit(request, action=f"{request.method} {request.url.path}")

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


# ── Request/Response models ──────────────────────────────────────────────────

class CompanyInspectRequest(BaseModel):
    listing_id: str = "auto"
    asking_price: float
    reference_price: Optional[float] = None
    # All startup fields
    company_name: str = ""
    sector: str = ""
    hq_country: str = ""
    hq_city: str = ""
    funding_stage: str = ""
    current_valuation_usd: float = 0
    total_funding_raised_usd: float = 0
    funding_efficiency_ratio: float = 0
    token_price_usd: float = 0
    annual_revenue_usd: float = 0
    revenue_growth_yoy_pct: float = 0
    gross_margin_pct: float = 0
    net_income_usd: float = 0
    monthly_burn_rate_usd: float = 0
    cash_on_hand_usd: float = 0
    runway_months: float = 0
    churn_rate_pct: float = 0
    top_customer_revenue_concentration_pct: float = 0
    nps_score: int = 0
    team_size: int = 0
    founders_prior_exits: int = 0
    has_lead_investor: bool = False
    lead_investor: str = "N/A"
    market_risk_score: int = 50
    regulatory_risk_score: int = 50
    total_customers: int = 0
    arr_usd: float = 0

    class Config:
        extra = "allow"


class PeerInspectRequest(BaseModel):
    listing_id: str = "auto"
    asking_rate: Optional[float] = None
    # All peer fields
    borrower_name: str = ""
    age: int = 0
    hq_country: str = ""
    hq_city: str = ""
    employment_status: str = "Unknown"
    years_employed: float = 0
    annual_income_usd: float = 0
    monthly_income_usd: float = 0
    existing_debt_usd: float = 0
    savings_usd: float = 0
    loan_amount_requested_usd: float = 0
    loan_purpose: str = ""
    loan_term_months: int = 12
    interest_rate_offered_pct: float = 15.0
    monthly_payment_usd: float = 0
    debt_to_income_ratio_pct: float = 0
    credit_score: int = 500
    missed_payments_last_2yrs: int = 0
    bankruptcies_on_record: int = 0
    loan_to_income_ratio: float = 0
    collateral_provided: bool = False
    collateral_type: str = "None"
    previous_loan_default: bool = False
    verified_identity: bool = False
    verified_income: bool = False
    default_probability_pct: float = 50

    class Config:
        extra = "allow"


class PriceCheckRequest(BaseModel):
    asking_price: float
    reference_price: float
    risk_score: int = 50


class BatchInspectRequest(BaseModel):
    companies: List[CompanyInspectRequest] = []
    peers: List[PeerInspectRequest] = []


# ── Inspection endpoints ─────────────────────────────────────────────────────

@app.post("/inspect/company")
async def inspect_company_endpoint(req: CompanyInspectRequest):
    """Full inspection of a company listing with risk scoring, price check, and AI explanation"""
    data = req.model_dump()
    ref_price = req.reference_price or req.token_price_usd or req.asking_price

    result = inspect_company(req.listing_id, data, req.asking_price, ref_price)

    # Generate AI explanation
    inspection_dict = {
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "decision": result.decision,
        "flags": result.flags,
    }
    explanation = await generate_explanation(data, inspection_dict, "company")
    result.explanation = explanation

    return {
        "listing_id": result.listing_id,
        "listing_type": result.listing_type,
        "decision": result.decision,
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "price_assessment": result.price_assessment,
        "flags": result.flags,
        "feature_scores": result.feature_scores,
        "ai_explanation": result.explanation,
        "inspected_at": result.inspected_at,
    }


@app.post("/inspect/peer")
async def inspect_peer_endpoint(req: PeerInspectRequest):
    """Full inspection of a peer listing with creditworthiness scoring and AI explanation"""
    data = req.model_dump()
    rate = req.asking_rate or req.interest_rate_offered_pct

    result = inspect_peer(req.listing_id, data, rate)

    inspection_dict = {
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "decision": result.decision,
        "flags": result.flags,
    }
    explanation = await generate_explanation(data, inspection_dict, "peer")
    result.explanation = explanation

    return {
        "listing_id": result.listing_id,
        "listing_type": result.listing_type,
        "decision": result.decision,
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "price_assessment": result.price_assessment,
        "flags": result.flags,
        "feature_scores": result.feature_scores,
        "ai_explanation": result.explanation,
        "inspected_at": result.inspected_at,
    }


@app.post("/inspect/price")
async def inspect_price_endpoint(req: PriceCheckRequest):
    """Quick price validation without full inspection"""
    result = validate_price(req.asking_price, req.reference_price, req.risk_score)
    return {
        "asking_price": result.asking_price,
        "reference_price": result.reference_price,
        "deviation_pct": result.deviation_pct,
        "decision": result.decision,
        "reason": result.reason,
    }


@app.post("/inspect/batch")
async def inspect_batch_endpoint(req: BatchInspectRequest):
    """Batch inspect multiple listings (for the combined pipeline from the whiteboard)"""
    results = {"companies": [], "peers": [], "summary": {}}

    total_approved = 0
    total_review = 0
    total_rejected = 0

    for c in req.companies:
        data = c.model_dump()
        ref = c.reference_price or c.token_price_usd or c.asking_price
        inspection = inspect_company(c.listing_id, data, c.asking_price, ref)

        inspection_dict = {
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "decision": inspection.decision,
            "flags": inspection.flags,
        }
        explanation = await generate_explanation(data, inspection_dict, "company")

        results["companies"].append({
            "listing_id": inspection.listing_id,
            "company_name": c.company_name,
            "decision": inspection.decision,
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "price_assessment": inspection.price_assessment,
            "flags": inspection.flags,
            "ai_explanation": explanation,
        })

        if inspection.decision == "approved":
            total_approved += 1
        elif inspection.decision == "manual_review":
            total_review += 1
        else:
            total_rejected += 1

    for p in req.peers:
        data = p.model_dump()
        rate = p.asking_rate or p.interest_rate_offered_pct
        inspection = inspect_peer(p.listing_id, data, rate)

        inspection_dict = {
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "decision": inspection.decision,
            "flags": inspection.flags,
        }
        explanation = await generate_explanation(data, inspection_dict, "peer")

        results["peers"].append({
            "listing_id": inspection.listing_id,
            "borrower_name": p.borrower_name,
            "decision": inspection.decision,
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "price_assessment": inspection.price_assessment,
            "flags": inspection.flags,
            "ai_explanation": explanation,
        })

        if inspection.decision == "approved":
            total_approved += 1
        elif inspection.decision == "manual_review":
            total_review += 1
        else:
            total_rejected += 1

    results["summary"] = {
        "total_inspected": len(req.companies) + len(req.peers),
        "approved": total_approved,
        "manual_review": total_review,
        "rejected": total_rejected,
    }

    return results


# ── Data browsing endpoints ──────────────────────────────────────────────────

@app.get("/data/startups")
async def get_startups(
    sector: Optional[str] = None,
    risk_tier: Optional[str] = None,
    min_score: int = 0,
    max_score: int = 100,
    limit: int = 50,
    offset: int = 0,
):
    """Browse startup data with AI risk scores"""
    if startup_df.empty:
        raise HTTPException(404, "Startup data not loaded")

    df = startup_df.copy()
    if sector:
        df = df[df["sector"].str.contains(sector, case=False, na=False)]
    if risk_tier:
        df = df[df["risk_tier"] == risk_tier]

    # Score all
    results = []
    for _, row in df.iterrows():
        data = row.to_dict()
        if isinstance(data.get("has_lead_investor"), str):
            data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"
        risk = score_company(data)
        if min_score <= risk.risk_score <= max_score:
            results.append({
                "startup_id": data.get("startup_id"),
                "company_name": data.get("company_name"),
                "sector": data.get("sector"),
                "hq_city": data.get("hq_city"),
                "hq_country": data.get("hq_country"),
                "funding_stage": data.get("funding_stage"),
                "token_price_usd": data.get("token_price_usd"),
                "current_valuation_usd": data.get("current_valuation_usd"),
                "revenue_growth_yoy_pct": data.get("revenue_growth_yoy_pct"),
                "runway_months": data.get("runway_months"),
                "ai_risk_score": risk.risk_score,
                "ai_risk_tier": risk.risk_tier,
                "ai_recommendation": risk.recommendation,
                "flags_count": len(risk.flags),
                "critical_flags": len([f for f in risk.flags if f["severity"] == "critical"]),
            })

    results.sort(key=lambda x: x["ai_risk_score"], reverse=True)
    total = len(results)
    results = results[offset:offset + limit]

    return {"startups": results, "total": total, "limit": limit, "offset": offset}


@app.get("/data/peers")
async def get_peers(
    min_score: int = 0,
    max_score: int = 100,
    min_credit: int = 0,
    limit: int = 50,
    offset: int = 0,
):
    """Browse P2P data with AI risk scores"""
    if p2p_df.empty:
        raise HTTPException(404, "P2P data not loaded")

    results = []
    for _, row in p2p_df.iterrows():
        data = row.to_dict()
        risk = score_peer(data)
        credit = data.get("credit_score", 0)
        if min_score <= risk.risk_score <= max_score and credit >= min_credit:
            results.append({
                "loan_id": data.get("loan_id"),
                "borrower_name": data.get("borrower_name"),
                "hq_city": data.get("hq_city"),
                "hq_country": data.get("hq_country"),
                "employment_status": data.get("employment_status"),
                "loan_amount_requested_usd": data.get("loan_amount_requested_usd"),
                "loan_purpose": data.get("loan_purpose"),
                "interest_rate_offered_pct": data.get("interest_rate_offered_pct"),
                "credit_score": credit,
                "default_probability_pct": data.get("default_probability_pct"),
                "ai_risk_score": risk.risk_score,
                "ai_risk_grade": risk.risk_grade,
                "ai_recommendation": risk.recommendation,
                "ai_max_rate": risk.max_suggested_rate,
                "flags_count": len(risk.flags),
                "critical_flags": len([f for f in risk.flags if f["severity"] == "critical"]),
            })

    results.sort(key=lambda x: x["ai_risk_score"], reverse=True)
    total = len(results)
    results = results[offset:offset + limit]

    return {"peers": results, "total": total, "limit": limit, "offset": offset}


@app.get("/data/stats")
async def get_platform_stats():
    """Aggregate risk statistics across all listings"""
    company_results = batch_score_companies(startup_df) if not startup_df.empty else []
    peer_results = batch_score_peers(p2p_df) if not p2p_df.empty else []

    company_scores = [r.risk_score for r in company_results]
    peer_scores = [r.risk_score for r in peer_results]
    all_scores = company_scores + peer_scores

    def tier_counts(results, attr="risk_tier"):
        tiers = {}
        for r in results:
            t = getattr(r, attr)
            tiers[t] = tiers.get(t, 0) + 1
        return tiers

    return {
        "total_listings": len(all_scores),
        "company_listings": len(company_scores),
        "peer_listings": len(peer_scores),
        "avg_risk_score": round(sum(all_scores) / len(all_scores), 1) if all_scores else 0,
        "avg_company_score": round(sum(company_scores) / len(company_scores), 1) if company_scores else 0,
        "avg_peer_score": round(sum(peer_scores) / len(peer_scores), 1) if peer_scores else 0,
        "company_tiers": tier_counts(company_results, "risk_tier"),
        "peer_grades": tier_counts(peer_results, "risk_grade"),
        "high_risk_count": len([s for s in all_scores if s < 30]),
        "auto_approve_eligible": len([s for s in all_scores if s >= 60]),
    }


# ── Startup detail with full scoring ─────────────────────────────────────────

@app.get("/data/startups/{startup_id}")
async def get_startup_detail(startup_id: str):
    """Get full AI analysis for a specific startup"""
    if startup_df.empty:
        raise HTTPException(404, "Data not loaded")

    row = startup_df[startup_df["startup_id"] == startup_id]
    if row.empty:
        raise HTTPException(404, f"Startup {startup_id} not found")

    data = row.iloc[0].to_dict()
    if isinstance(data.get("has_lead_investor"), str):
        data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"

    result = inspect_company(startup_id, data, data.get("token_price_usd", 0), data.get("token_price_usd", 0))

    inspection_dict = {
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "decision": result.decision,
        "flags": result.flags,
    }
    explanation = await generate_explanation(data, inspection_dict, "company")

    return {
        "startup_data": data,
        "inspection": {
            "decision": result.decision,
            "risk_score": result.risk_score,
            "risk_tier": result.risk_tier,
            "recommendation": result.recommendation,
            "price_assessment": result.price_assessment,
            "flags": result.flags,
            "feature_scores": result.feature_scores,
        },
        "ai_explanation": explanation,
    }


@app.get("/data/peers/{loan_id}")
async def get_peer_detail(loan_id: str):
    """Get full AI analysis for a specific peer listing"""
    if p2p_df.empty:
        raise HTTPException(404, "Data not loaded")

    row = p2p_df[p2p_df["loan_id"] == loan_id]
    if row.empty:
        raise HTTPException(404, f"Loan {loan_id} not found")

    data = row.iloc[0].to_dict()
    rate = data.get("interest_rate_offered_pct", 15)
    result = inspect_peer(loan_id, data, rate)

    inspection_dict = {
        "risk_score": result.risk_score,
        "risk_tier": result.risk_tier,
        "recommendation": result.recommendation,
        "decision": result.decision,
        "flags": result.flags,
    }
    explanation = await generate_explanation(data, inspection_dict, "peer")

    return {
        "peer_data": data,
        "inspection": {
            "decision": result.decision,
            "risk_score": result.risk_score,
            "risk_tier": result.risk_tier,
            "recommendation": result.recommendation,
            "price_assessment": result.price_assessment,
            "flags": result.flags,
            "feature_scores": result.feature_scores,
        },
        "ai_explanation": explanation,
    }


# ── Lightning Transaction Pipeline ───────────────────────────────────────────

from services.lightning.pipeline import (
    execute_lightning_transaction,
    create_invoice,
    request_edge_quote,
    _usd_to_sats,
    _sats_to_usd,
    BTC_PRICE_USD,
    SATS_PER_BTC,
)



class BuyRequest(BaseModel):
    listing_id: str
    listing_type: str = "company"  # "company" or "peer"
    buyer_wallet: str
    quantity: int = 1

    class Config:
        extra = "allow"


class QuickBuyRequest(BaseModel):
    """Buy directly using startup_id or loan_id — system looks up everything"""
    asset_id: str  # STP-001 or P2P-001
    buyer_wallet: str
    quantity: int = 1


@app.post("/transaction/buy")
async def buy_via_lightning(req: QuickBuyRequest):
    """
    The main buy endpoint. Investor provides the asset ID and quantity.
    System: looks up the listing → runs inspector → if approved → executes Lightning transaction.
    This is the FULL PIPELINE from your whiteboard.
    """
    asset_id = req.asset_id
    buyer = req.buyer_wallet

    # ── Step 1: Look up the listing ──────────────────────────────────────
    if asset_id.startswith("STP"):
        if startup_df.empty:
            raise HTTPException(404, "Startup data not loaded")
        row = startup_df[startup_df["startup_id"] == asset_id]
        if row.empty:
            raise HTTPException(404, f"Startup {asset_id} not found")

        data = row.iloc[0].to_dict()
        if isinstance(data.get("has_lead_investor"), str):
            data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"

        listing_type = "company"
        asset_name = data.get("company_name", asset_id)
        price_per_unit = data.get("token_price_usd", 0)
        seller_address = f"bc1q_{asset_name.lower().replace(' ', '_')}_treasury"

    elif asset_id.startswith("P2P"):
        if p2p_df.empty:
            raise HTTPException(404, "P2P data not loaded")
        row = p2p_df[p2p_df["loan_id"] == asset_id]
        if row.empty:
            raise HTTPException(404, f"Loan {asset_id} not found")

        data = row.iloc[0].to_dict()
        listing_type = "peer"
        asset_name = f"{data.get('borrower_name', asset_id)} Loan Token"
        price_per_unit = data.get("loan_amount_requested_usd", 0) / 100  # price per token (100 tokens per loan)
        seller_address = f"bc1q_{data.get('borrower_name', 'peer').lower().replace(' ', '_')}"

    else:
        raise HTTPException(400, "asset_id must start with STP- (startup) or P2P- (peer)")

    # ── Step 2: Run inspector ────────────────────────────────────────────
    if listing_type == "company":
        inspection = inspect_company(asset_id, data, price_per_unit, price_per_unit)
    else:
        rate = data.get("interest_rate_offered_pct", 15)
        inspection = inspect_peer(asset_id, data, rate)

    # Generate AI explanation
    inspection_dict = {
        "risk_score": inspection.risk_score,
        "risk_tier": inspection.risk_tier,
        "recommendation": inspection.recommendation,
        "decision": inspection.decision,
        "flags": inspection.flags,
    }
    explanation = await generate_explanation(data, inspection_dict, listing_type)

    # ── Step 3: Execute Lightning transaction (only if approved) ─────────
    tx_result = execute_lightning_transaction(
        listing_id=asset_id,
        listing_type=listing_type,
        buyer_address=buyer,
        seller_address=seller_address,
        asset_name=asset_name,
        quantity=req.quantity,
        price_per_unit_usd=price_per_unit,
        risk_score=inspection.risk_score,
        inspector_decision=inspection.decision,
    )

    return {
        "transaction_id": tx_result.transaction_id,
        "status": tx_result.status,
        "listing": {
            "id": asset_id,
            "type": listing_type,
            "name": asset_name,
            "quantity": req.quantity,
            "price_per_unit": price_per_unit,
            "total_usd": round(req.quantity * price_per_unit, 2),
        },
        "inspector": {
            "decision": inspection.decision,
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "flags_count": len(inspection.flags),
            "ai_explanation": explanation,
        },
        "lightning": {
            "invoice": tx_result.invoice,
            "edge_quote": tx_result.edge_quote,
            "payment_preimage": tx_result.payment_preimage,
            "taproot_tx_hash": tx_result.taproot_tx_hash,
            "settlement_time_ms": tx_result.settlement_time_ms,
        },
        "certificate": tx_result.certificate,
        "pipeline_stages": tx_result.pipeline_stages,
    }


@app.post("/transaction/quote")
async def get_transaction_quote(req: QuickBuyRequest):
    """
    Get a quote WITHOUT executing — shows investor what they'd pay.
    Inspector runs, edge node quotes, but no payment happens.
    """
    asset_id = req.asset_id

    if asset_id.startswith("STP"):
        if startup_df.empty:
            raise HTTPException(404, "Data not loaded")
        row = startup_df[startup_df["startup_id"] == asset_id]
        if row.empty:
            raise HTTPException(404, f"Startup {asset_id} not found")
        data = row.iloc[0].to_dict()
        if isinstance(data.get("has_lead_investor"), str):
            data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"
        asset_name = data.get("company_name", asset_id)
        price_per_unit = data.get("token_price_usd", 0)
        listing_type = "company"
    elif asset_id.startswith("P2P"):
        if p2p_df.empty:
            raise HTTPException(404, "Data not loaded")
        row = p2p_df[p2p_df["loan_id"] == asset_id]
        if row.empty:
            raise HTTPException(404, f"Loan {asset_id} not found")
        data = row.iloc[0].to_dict()
        asset_name = f"{data.get('borrower_name', asset_id)} Loan Token"
        price_per_unit = data.get("loan_amount_requested_usd", 0) / 100
        listing_type = "peer"
    else:
        raise HTTPException(400, "asset_id must start with STP- or P2P-")

    # Inspector check
    if listing_type == "company":
        inspection = inspect_company(asset_id, data, price_per_unit, price_per_unit)
    else:
        inspection = inspect_peer(asset_id, data, data.get("interest_rate_offered_pct", 15))

    # Edge node quote
    quote = request_edge_quote(asset_name, req.quantity, price_per_unit)
    total_usd = round(req.quantity * price_per_unit, 2)

    return {
        "asset_id": asset_id,
        "asset_name": asset_name,
        "listing_type": listing_type,
        "quantity": req.quantity,
        "price_per_unit_usd": price_per_unit,
        "total_usd": total_usd,
        "total_sats": _usd_to_sats(total_usd),
        "btc_price_usd": BTC_PRICE_USD,
        "inspector": {
            "decision": inspection.decision,
            "risk_score": inspection.risk_score,
            "risk_tier": inspection.risk_tier,
            "recommendation": inspection.recommendation,
            "can_buy": inspection.decision == "approved",
        },
        "edge_quote": {
            "quote_id": quote.quote_id,
            "edge_node": quote.edge_node_id,
            "spread_pct": quote.spread_pct,
            "total_with_spread_sats": quote.total_sats,
            "total_with_spread_usd": quote.total_usd,
            "valid_until": quote.valid_until,
        },
    }


# ── Checkout: Cart → Inspector → Lightning Pipeline ──────────────────────────

class CartItem(BaseModel):
    asset_id: str       # STP-001 or P2P-001
    quantity: int = 1


class CheckoutRequest(BaseModel):
    buyer_wallet: str
    cart: List[CartItem]


@app.post("/checkout")
async def checkout(req: CheckoutRequest):
    """
    THE MAIN ENDPOINT YOUR BACKEND CALLS ON CHECKOUT.

    Flow:
    1. Backend team's cart sends list of items here
    2. Each item gets inspected (risk scored)
    3. Approved items go through Lightning pipeline
    4. Rejected items are returned with reason
    5. Response has everything: what succeeded, what failed, certificates

    Tell your backend team: POST to /checkout with buyer_wallet + cart array.
    That's it. Everything else happens here.
    """
    if not req.cart:
        raise HTTPException(400, "Cart is empty")

    results = {
        "checkout_id": f"chk_{secrets.token_hex(8)}",
        "buyer_wallet": req.buyer_wallet,
        "items_in_cart": len(req.cart),
        "processed": [],
        "failed": [],
        "summary": {},
    }

    total_usd = 0
    total_sats = 0
    total_settled = 0
    total_rejected = 0
    total_settlement_ms = 0
    all_certificates = []

    for item in req.cart:
        asset_id = item.asset_id

        # ── Look up the listing ──────────────────────────────────────────
        try:
            if asset_id.startswith("STP"):
                if startup_df.empty:
                    results["failed"].append({"asset_id": asset_id, "error": "Startup data not loaded"})
                    total_rejected += 1
                    continue

                row = startup_df[startup_df["startup_id"] == asset_id]
                if row.empty:
                    results["failed"].append({"asset_id": asset_id, "error": f"Startup {asset_id} not found"})
                    total_rejected += 1
                    continue

                data = row.iloc[0].to_dict()
                if isinstance(data.get("has_lead_investor"), str):
                    data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"

                listing_type = "company"
                asset_name = data.get("company_name", asset_id)
                price_per_unit = data.get("token_price_usd", 0)
                seller_address = f"bc1q_{asset_name.lower().replace(' ', '_')}_treasury"

            elif asset_id.startswith("P2P"):
                if p2p_df.empty:
                    results["failed"].append({"asset_id": asset_id, "error": "P2P data not loaded"})
                    total_rejected += 1
                    continue

                row = p2p_df[p2p_df["loan_id"] == asset_id]
                if row.empty:
                    results["failed"].append({"asset_id": asset_id, "error": f"Loan {asset_id} not found"})
                    total_rejected += 1
                    continue

                data = row.iloc[0].to_dict()
                listing_type = "peer"
                asset_name = f"{data.get('borrower_name', asset_id)} Loan Token"
                price_per_unit = data.get("loan_amount_requested_usd", 0) / 100
                seller_address = f"bc1q_{data.get('borrower_name', 'peer').lower().replace(' ', '_')}"

            else:
                results["failed"].append({"asset_id": asset_id, "error": "Invalid asset_id format"})
                total_rejected += 1
                continue

            # ── Run inspector ────────────────────────────────────────────
            if listing_type == "company":
                inspection = inspect_company(asset_id, data, price_per_unit, price_per_unit)
            else:
                rate = data.get("interest_rate_offered_pct", 15)
                inspection = inspect_peer(asset_id, data, rate)

            # AI explanation
            inspection_dict = {
                "risk_score": inspection.risk_score,
                "risk_tier": inspection.risk_tier,
                "recommendation": inspection.recommendation,
                "decision": inspection.decision,
                "flags": inspection.flags,
            }
            explanation = await generate_explanation(data, inspection_dict, listing_type)

            # ── Lightning pipeline ───────────────────────────────────────
            tx_result = execute_lightning_transaction(
                listing_id=asset_id,
                listing_type=listing_type,
                buyer_address=req.buyer_wallet,
                seller_address=seller_address,
                asset_name=asset_name,
                quantity=item.quantity,
                price_per_unit_usd=price_per_unit,
                risk_score=inspection.risk_score,
                inspector_decision=inspection.decision,
            )

            item_usd = round(item.quantity * price_per_unit, 2)

            if tx_result.status == "completed":
                total_settled += 1
                total_usd += item_usd
                total_sats += tx_result.invoice.get("amount_sats", 0)
                total_settlement_ms += tx_result.settlement_time_ms
                all_certificates.append(tx_result.certificate)

                results["processed"].append({
                    "asset_id": asset_id,
                    "asset_name": asset_name,
                    "type": listing_type,
                    "quantity": item.quantity,
                    "price_per_unit": price_per_unit,
                    "total_usd": item_usd,
                    "status": "completed",
                    "transaction_id": tx_result.transaction_id,
                    "inspector": {
                        "decision": "approved",
                        "risk_score": inspection.risk_score,
                        "risk_tier": inspection.risk_tier,
                        "ai_explanation": explanation,
                    },
                    "lightning": {
                        "settlement_time_ms": tx_result.settlement_time_ms,
                        "fee_sats": next((s["data"]["fee_sats"] for s in tx_result.pipeline_stages if s.get("stage") == "payment_routed" and "data" in s), 0),
                        "hops": next((s["data"]["hops"] for s in tx_result.pipeline_stages if s.get("stage") == "payment_routed" and "data" in s), 0),  
                        "taproot_tx_hash": tx_result.taproot_tx_hash,
                    },
                    "certificate_id": tx_result.certificate.get("certificate_id", ""),
                    "pipeline_stages": tx_result.pipeline_stages,
                })

            else:
                total_rejected += 1
                results["failed"].append({
                    "asset_id": asset_id,
                    "asset_name": asset_name,
                    "type": listing_type,
                    "quantity": item.quantity,
                    "status": "rejected",
                    "reason": tx_result.pipeline_stages[0]["message"] if tx_result.pipeline_stages else "Unknown",
                    "inspector": {
                        "decision": inspection.decision,
                        "risk_score": inspection.risk_score,
                        "risk_tier": inspection.risk_tier,
                        "ai_explanation": explanation,
                    },
                })

        except Exception as e:
            total_rejected += 1
            results["failed"].append({
                "asset_id": asset_id,
                "error": str(e),
            })

    # ── Build success message + invoice ──────────────────────────────────
    from datetime import datetime, timezone as tz

    now = datetime.now(tz.utc).isoformat()

    if total_settled > 0:
        status = "success"
        message = f"Transaction complete! {total_settled} item(s) settled via Lightning Network in {round(total_settlement_ms / max(total_settled, 1))}ms average."
        if total_rejected > 0:
            message += f" {total_rejected} item(s) were blocked by the risk inspector."
    elif total_rejected > 0:
        status = "failed"
        message = f"All {total_rejected} item(s) were blocked by the risk inspector. No transactions were processed."
    else:
        status = "empty"
        message = "No items in cart."

    results["status"] = status
    results["message"] = message

    results["summary"] = {
        "total_items": len(req.cart),
        "settled": total_settled,
        "rejected": total_rejected,
        "total_usd": round(total_usd, 2),
        "total_sats": total_sats,
        "total_btc": round(total_sats / SATS_PER_BTC, 8) if total_sats > 0 else 0,
        "avg_settlement_ms": round(total_settlement_ms / total_settled) if total_settled > 0 else 0,
        "btc_price_usd": BTC_PRICE_USD,
        "certificates_issued": len(all_certificates),
    }

    # ── Invoice (what the frontend shows as receipt) ─────────────────────
    results["invoice"] = {
        "invoice_number": f"INV-{results['checkout_id'].replace('chk_', '').upper()[:8]}",
        "date": now,
        "buyer": req.buyer_wallet,
        "payment_method": "Lightning Network (Bitcoin)",
        "line_items": [
            {
                "asset": item_result["asset_name"],
                "type": item_result["type"],
                "quantity": item_result["quantity"],
                "unit_price_usd": item_result["price_per_unit"],
                "subtotal_usd": item_result["total_usd"],
                "risk_score": item_result["inspector"]["risk_score"],
                "transaction_id": item_result["transaction_id"],
            }
            for item_result in results["processed"]
        ],
        "subtotal_usd": round(total_usd, 2),
        "lightning_fees_sats": sum(
            item_result.get("lightning", {}).get("fee_sats", 0)
            for item_result in results["processed"]
        ),
        "lightning_fees_usd": round(
            sum(
                item_result.get("lightning", {}).get("fee_sats", 0)
                for item_result in results["processed"]
            ) / SATS_PER_BTC * BTC_PRICE_USD, 4
        ) if total_settled > 0 else 0,
        "total_usd": round(total_usd, 2),
        "total_sats": total_sats,
        "total_btc": round(total_sats / SATS_PER_BTC, 8) if total_sats > 0 else 0,
        "settlement_speed": f"{round(total_settlement_ms / max(total_settled, 1))}ms average",
        "status": "PAID" if total_settled > 0 else "FAILED",
    }

    results["certificates"] = all_certificates

    # ── What the investor now owns (for portfolio update) ────────────────
    results["investor_portfolio_update"] = [
        {
            "asset_id": item_result["asset_id"],
            "asset_name": item_result["asset_name"],
            "type": item_result["type"],
            "shares_acquired": item_result["quantity"],
            "purchase_price_per_share": item_result["price_per_unit"],
            "total_invested": item_result["total_usd"],
            "certificate_id": item_result["certificate_id"],
            "taproot_tx_hash": item_result["lightning"]["taproot_tx_hash"],
        }
        for item_result in results["processed"]
    ]

    return results


import secrets


# ── Taproot Assets Endpoints ─────────────────────────────────────────────────

from services.taproot.engine import engine as taproot_engine


class MintRequest(BaseModel):
    asset_name: str
    asset_type: str = "company_stock"  # or "peer_token"
    issuer_address: str
    total_supply: int
    metadata: dict = {}


class TransferRequest(BaseModel):
    asset_id: str
    from_address: str
    to_address: str
    quantity: int


@app.post("/taproot/mint")
async def mint_asset(req: MintRequest):
    """
    Mint new Taproot Asset tokens.
    CEO calls this to tokenize company shares.
    """
    result = taproot_engine.mint_asset(
        asset_name=req.asset_name,
        asset_type=req.asset_type,
        issuer_address=req.issuer_address,
        total_supply=req.total_supply,
        metadata=req.metadata,
    )
    return result


@app.post("/taproot/transfer")
async def transfer_asset(req: TransferRequest):
    """
    Transfer tokens between wallets.
    Updates the Sparse-Merkle Tree and generates transfer proof.
    """
    result = taproot_engine.transfer(
        asset_id=req.asset_id,
        from_address=req.from_address,
        to_address=req.to_address,
        quantity=req.quantity,
    )
    if result.get("status") == "error":
        raise HTTPException(400, result["message"])
    return result


@app.get("/taproot/proof/{asset_id}/{owner_address}")
async def get_ownership_proof(asset_id: str, owner_address: str):
    """
    Get ownership proof for the inspector.
    Seller calls this before creating a listing.
    Returns certificate + Merkle inclusion proof.
    """
    result = taproot_engine.generate_certificate(asset_id, owner_address)
    if result.get("status") == "error":
        raise HTTPException(404, result["message"])
    return result


@app.get("/taproot/verify/{asset_id}/{owner_address}/{quantity}")
async def verify_ownership(asset_id: str, owner_address: str, quantity: int):
    """
    Verify ownership — does this address own this many tokens?
    Inspector calls this during listing validation.
    """
    result = taproot_engine.verify_ownership(asset_id, owner_address, quantity)
    return result


@app.get("/taproot/balance/{asset_id}/{owner_address}")
async def get_balance(asset_id: str, owner_address: str):
    """Check token balance for an address"""
    return taproot_engine.get_balance(asset_id, owner_address)


@app.get("/taproot/asset/{asset_id}")
async def get_asset_info(asset_id: str):
    """Get full info about a minted asset including all holders"""
    result = taproot_engine.get_asset_info(asset_id)
    if result.get("status") == "error":
        raise HTTPException(404, result["message"])
    return result


@app.get("/taproot/assets")
async def list_all_assets():
    """List all minted Taproot Assets"""
    return {"assets": taproot_engine.get_all_assets(), "merkle_root": taproot_engine.merkle_tree.root}


@app.get("/taproot/transfers")
async def get_transfers(asset_id: Optional[str] = None, address: Optional[str] = None):
    """Get transfer history"""
    return {"transfers": taproot_engine.get_transfer_history(asset_id, address)}


@app.post("/taproot/demo/setup")
async def setup_demo_data():
    """
    One-click demo setup: mints tokens for your sample startups and peers,
    distributes to demo wallets. Run this once before the hackathon demo.
    """
    results = {"minted": [], "distributed": [], "merkle_root": ""}

    # Mint company tokens from startup data
    if not startup_df.empty:
        for _, row in startup_df.head(10).iterrows():
            data = row.to_dict()
            name = data.get("company_name", "Unknown")
            supply = data.get("available_tokens", 1000)
            issuer = f"bc1q_{name.lower().replace(' ', '_')}_treasury"

            mint_result = taproot_engine.mint_asset(
                asset_name=name,
                asset_type="company_stock",
                issuer_address=issuer,
                total_supply=int(supply),
                metadata={"startup_id": data.get("startup_id"), "sector": data.get("sector")},
            )
            results["minted"].append({
                "asset_id": mint_result["asset_id"],
                "name": name,
                "supply": int(supply),
            })

            # Distribute some tokens to a demo founder
            asset_id = mint_result["asset_id"]
            founder = "bc1q_alice_founder_demo"
            dist_qty = min(100, int(supply) // 10)
            transfer_result = taproot_engine.transfer(asset_id, issuer, founder, dist_qty)
            if transfer_result.get("status") == "completed":
                results["distributed"].append({
                    "asset_id": asset_id,
                    "to": founder,
                    "quantity": dist_qty,
                })

    # Mint peer tokens
    if not p2p_df.empty:
        for _, row in p2p_df.head(5).iterrows():
            data = row.to_dict()
            name = data.get("borrower_name", "Unknown")
            loan_amount = data.get("loan_amount_requested_usd", 10000)
            tokens = 100  # 100 tokens per loan
            borrower = f"bc1q_{name.lower().replace(' ', '_')}"

            mint_result = taproot_engine.mint_asset(
                asset_name=f"{name} Loan",
                asset_type="peer_token",
                issuer_address=borrower,
                total_supply=tokens,
                metadata={"loan_id": data.get("loan_id"), "loan_amount": loan_amount},
            )
            results["minted"].append({
                "asset_id": mint_result["asset_id"],
                "name": f"{name} Loan",
                "supply": tokens,
            })

    results["merkle_root"] = taproot_engine.merkle_tree.root
    results["total_assets"] = len(taproot_engine.assets)
    results["total_balances"] = len(taproot_engine.balances)
    results["message"] = f"Demo setup complete: {len(results['minted'])} assets minted, {len(results['distributed'])} distributions"

    return results


# ── Certificate Merkle Anchoring (bridges Taproot ↔ Ethereum) ────────────────

from services.merkle import certificate_batcher, verify_proof, to_hex, from_hex, hash_leaf, proof_to_hex


class AddCertificateRequest(BaseModel):
    listing_id: str
    certificate_data: str  # raw certificate content or JSON string


class VerifyProofRequest(BaseModel):
    leaf_hash: str
    proof: list  # list of hex strings
    merkle_root: str


@app.post("/merkle/add-certificate")
async def add_certificate_to_batch(req: AddCertificateRequest):
    """
    Add a certificate hash to the pending Merkle batch.
    Called when a secondary listing is created with a certificate.
    The hash will be included in the next anchor batch.
    """
    cert_hash = certificate_batcher.add_certificate(req.listing_id, req.certificate_data)
    return {
        "listing_id": req.listing_id,
        "certificate_hash": cert_hash,
        "pending_batch_size": certificate_batcher.get_pending_count(),
        "status": "queued",
        "message": "Certificate hash added to pending batch. Call POST /merkle/anchor-batch to build tree and anchor on-chain.",
    }


@app.post("/merkle/anchor-batch")
async def anchor_certificate_batch():
    """
    Build Merkle tree from all pending certificates and return the root.
    
    YOUR BACKEND TEAMMATE calls this from POST /inspector/anchor-batch.
    After getting the root, they submit it to CertificateAnchor.sol on Sepolia.
    Then update each listing with its individual proof.

    This is THE WOW TECH feature — hand-rolled Merkle tree, no libraries,
    root verifiable on both Ethereum (Sepolia Etherscan) and in this API.
    """
    if certificate_batcher.get_pending_count() == 0:
        raise HTTPException(400, "No pending certificates to batch")

    batch = certificate_batcher.build_batch()

    return {
        "merkle_root": batch["merkle_root"],
        "batch_size": batch["batch_size"],
        "tree_depth": batch["tree_depth"],
        "listings": batch["listings"],
        "proofs": batch["proofs"],
        "status": "anchored",
        "message": f"Merkle tree built with {batch['batch_size']} certificates. Root: {batch['merkle_root'][:16]}... Submit this root to CertificateAnchor.sol on Sepolia.",
        "next_step": "Call CertificateAnchor.anchorBatch(root) on Ethereum Sepolia, then update each listing with its proof from the 'proofs' field.",
    }


@app.post("/merkle/verify")
async def verify_merkle_proof(req: VerifyProofRequest):
    """
    Verify a certificate's Merkle proof.
    Anyone can call this — it's the same verification that
    CertificateAnchor.verifyCertificate() does on-chain.

    Judges can:
    1. Call this endpoint with the proof from a listing
    2. Check CertificateAnchor on Sepolia Etherscan for the anchored root
    3. Confirm both match — off-chain and on-chain verification agree
    """
    is_valid = certificate_batcher.verify_certificate(
        req.leaf_hash, req.proof, req.merkle_root
    )
    return {
        "leaf_hash": req.leaf_hash,
        "merkle_root": req.merkle_root,
        "proof_length": len(req.proof),
        "verified": is_valid,
        "message": "Proof is VALID — this certificate is in the anchored batch" if is_valid else "Proof INVALID — certificate not found in this batch",
        "on_chain_check": f"Verify on Etherscan: call CertificateAnchor.verifyCertificate({req.leaf_hash[:16]}..., {req.merkle_root[:16]}..., proof) — should return {is_valid}",
    }


@app.get("/merkle/batches")
async def list_anchored_batches():
    """List all anchored Merkle batches"""
    return {
        "total_batches": len(certificate_batcher.anchored_batches),
        "pending_certificates": certificate_batcher.get_pending_count(),
        "batches": [
            {
                "merkle_root": b["merkle_root"],
                "batch_size": b["batch_size"],
                "tree_depth": b["tree_depth"],
                "listings": b["listings"],
            }
            for b in certificate_batcher.anchored_batches
        ],
    }


# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "startups_loaded": len(startup_df),
        "peers_loaded": len(p2p_df),
        "llm_provider": LLM_PROVIDER,
        "gemini_configured": bool(os.getenv("AIzaSyBWlWVTEsKylp0o8y1MX4hkcFtxPaszqt8")),
        "lightning_pipeline": "active",
        "taproot_assets": len(taproot_engine.assets),
        "taproot_merkle_root": taproot_engine.merkle_tree.root[:16] + "..." if taproot_engine.merkle_tree.root else None,
        "certificate_batches": len(certificate_batcher.anchored_batches),
        "pending_certificates": certificate_batcher.get_pending_count(),
        "btc_price_usd": BTC_PRICE_USD,
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)