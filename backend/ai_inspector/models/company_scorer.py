"""
Company Risk Scorer
Scores startup/company listings based on financial health, growth metrics, and market risk.
Uses both a weighted rule engine (primary) and an optional trained ML model (secondary).
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field


@dataclass
class CompanyRiskResult:
    risk_score: int  # 0-100, higher = safer
    risk_tier: str
    recommendation: str
    flags: list = field(default_factory=list)
    feature_scores: dict = field(default_factory=dict)


# ── Feature weights (tuned for startup equity risk) ──────────────────────────
WEIGHTS = {
    "runway": 0.18,
    "revenue_growth": 0.15,
    "churn": 0.12,
    "gross_margin": 0.10,
    "burn_efficiency": 0.10,
    "lead_investor": 0.08,
    "funding_efficiency": 0.07,
    "team_strength": 0.05,
    "customer_concentration": 0.05,
    "nps": 0.05,
    "market_risk": 0.03,
    "regulatory_risk": 0.02,
}


def _clamp(val, lo=0.0, hi=1.0):
    return max(lo, min(hi, val))


def _score_runway(months: float) -> float:
    """24+ months = perfect, <3 months = critical"""
    if months >= 24:
        return 1.0
    if months <= 0:
        return 0.0
    return _clamp(months / 24)


def _score_revenue_growth(pct: float) -> float:
    """100%+ = great, negative = bad"""
    if pct >= 100:
        return 1.0
    if pct <= -50:
        return 0.0
    return _clamp((pct + 50) / 150)


def _score_churn(pct: float) -> float:
    """<5% = excellent, >40% = terrible (inverted)"""
    if pct <= 3:
        return 1.0
    if pct >= 50:
        return 0.0
    return _clamp(1 - (pct - 3) / 47)


def _score_gross_margin(pct: float) -> float:
    """70%+ = SaaS-like, <20% = commodity"""
    if pct >= 75:
        return 1.0
    if pct <= 0:
        return 0.0
    return _clamp(pct / 75)


def _score_burn_efficiency(cash: float, burn: float) -> float:
    """How efficiently they use cash relative to burn"""
    if burn <= 0:
        return 1.0  # Not burning cash
    ratio = cash / (burn * 12)  # Years of cash
    return _clamp(ratio / 3)  # 3+ years = perfect


def _score_funding_efficiency(ratio: float) -> float:
    """Valuation / funding raised. Higher = more capital efficient"""
    if ratio >= 10:
        return 1.0
    if ratio <= 1:
        return 0.0
    return _clamp((ratio - 1) / 9)


def _score_team(team_size: int, prior_exits: int) -> float:
    """Experienced founders + adequate team"""
    team_score = _clamp(team_size / 100)  # 100+ = full team
    exit_score = _clamp(prior_exits / 2)  # 2+ exits = proven
    return team_score * 0.4 + exit_score * 0.6


def _score_customer_concentration(pct: float) -> float:
    """<10% = diversified, >30% = risky (inverted)"""
    if pct <= 5:
        return 1.0
    if pct >= 40:
        return 0.0
    return _clamp(1 - (pct - 5) / 35)


def _score_nps(score: int) -> float:
    """50+ = great, <0 = terrible"""
    if score >= 70:
        return 1.0
    if score <= -10:
        return 0.0
    return _clamp((score + 10) / 80)


def _score_market_risk(score: int) -> float:
    """Lower = better (inverted from 0-100 scale)"""
    return _clamp(1 - score / 100)


def _score_regulatory_risk(score: int) -> float:
    """Lower = better (inverted from 0-100 scale)"""
    return _clamp(1 - score / 100)


def score_company(data: dict) -> CompanyRiskResult:
    """
    Score a company listing. Accepts a dict with startup fields.
    Returns a CompanyRiskResult with 0-100 score, tier, recommendation, and flags.
    """
    flags = []

    # Calculate individual feature scores
    feature_scores = {
        "runway": _score_runway(data.get("runway_months", 0)),
        "revenue_growth": _score_revenue_growth(data.get("revenue_growth_yoy_pct", 0)),
        "churn": _score_churn(data.get("churn_rate_pct", 50)),
        "gross_margin": _score_gross_margin(data.get("gross_margin_pct", 0)),
        "burn_efficiency": _score_burn_efficiency(
            data.get("cash_on_hand_usd", 0),
            data.get("monthly_burn_rate_usd", 1)
        ),
        "lead_investor": 1.0 if data.get("has_lead_investor") else 0.0,
        "funding_efficiency": _score_funding_efficiency(data.get("funding_efficiency_ratio", 0)),
        "team_strength": _score_team(
            data.get("team_size", 0),
            data.get("founders_prior_exits", 0)
        ),
        "customer_concentration": _score_customer_concentration(
            data.get("top_customer_revenue_concentration_pct", 0)
        ),
        "nps": _score_nps(data.get("nps_score", 0)),
        "market_risk": _score_market_risk(data.get("market_risk_score", 50)),
        "regulatory_risk": _score_regulatory_risk(data.get("regulatory_risk_score", 50)),
    }

    # Weighted composite score
    composite = sum(feature_scores[k] * WEIGHTS[k] for k in WEIGHTS)
    risk_score = int(round(composite * 100))
    risk_score = max(1, min(99, risk_score))

    # Generate flags
    runway = data.get("runway_months", 0)
    if runway < 3:
        flags.append({"severity": "critical", "message": f"Runway critically low at {runway:.1f} months"})
    elif runway < 6:
        flags.append({"severity": "warning", "message": f"Runway below 6 months ({runway:.1f} mo)"})

    growth = data.get("revenue_growth_yoy_pct", 0)
    if growth < -20:
        flags.append({"severity": "critical", "message": f"Revenue declining at {growth:.1f}% YoY"})

    churn = data.get("churn_rate_pct", 0)
    if churn > 30:
        flags.append({"severity": "critical", "message": f"Churn rate critically high at {churn:.1f}%"})
    elif churn > 15:
        flags.append({"severity": "warning", "message": f"Elevated churn rate at {churn:.1f}%"})

    margin = data.get("gross_margin_pct", 0)
    if margin < 15:
        flags.append({"severity": "warning", "message": f"Very low gross margin at {margin:.1f}%"})

    conc = data.get("top_customer_revenue_concentration_pct", 0)
    if conc > 25:
        flags.append({"severity": "warning", "message": f"High customer concentration at {conc:.1f}%"})

    if not data.get("has_lead_investor"):
        flags.append({"severity": "info", "message": "No lead investor identified"})

    nps = data.get("nps_score", 0)
    if nps < 0:
        flags.append({"severity": "warning", "message": f"Negative NPS score ({nps})"})

    # Determine tier and recommendation
    if risk_score >= 75:
        risk_tier = "Low Risk"
        recommendation = "Strong Buy"
    elif risk_score >= 60:
        risk_tier = "Medium Risk"
        recommendation = "Buy"
    elif risk_score >= 45:
        risk_tier = "Medium-High Risk"
        recommendation = "Hold / Speculative"
    elif risk_score >= 25:
        risk_tier = "High Risk"
        recommendation = "Avoid / High Speculative"
    else:
        risk_tier = "Critical Risk (Near-Bankrupt)"
        recommendation = "Do Not Invest"

    return CompanyRiskResult(
        risk_score=risk_score,
        risk_tier=risk_tier,
        recommendation=recommendation,
        flags=flags,
        feature_scores={k: round(v, 3) for k, v in feature_scores.items()},
    )


def batch_score_companies(df: pd.DataFrame) -> list[CompanyRiskResult]:
    """Score an entire DataFrame of startups"""
    results = []
    for _, row in df.iterrows():
        data = row.to_dict()
        # Handle boolean conversion
        if isinstance(data.get("has_lead_investor"), str):
            data["has_lead_investor"] = data["has_lead_investor"].lower() == "true"
        results.append(score_company(data))
    return results
