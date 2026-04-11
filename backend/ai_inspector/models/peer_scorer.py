"""
Peer Risk Scorer
Scores P2P / individual listings based on creditworthiness, income stability,
default probability, and collateral.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field


@dataclass
class PeerRiskResult:
    risk_score: int  # 0-100, higher = safer
    risk_grade: str  # A, B, C, D, F
    recommendation: str
    max_suggested_rate: float  # suggested interest rate cap
    flags: list = field(default_factory=list)
    feature_scores: dict = field(default_factory=dict)


# ── Feature weights (tuned for P2P lending risk) ────────────────────────────
WEIGHTS = {
    "credit_score": 0.22,
    "default_probability": 0.20,
    "debt_to_income": 0.15,
    "loan_to_income": 0.10,
    "payment_history": 0.10,
    "income_stability": 0.08,
    "collateral": 0.06,
    "verification": 0.05,
    "savings_buffer": 0.04,
}


def _clamp(val, lo=0.0, hi=1.0):
    return max(lo, min(hi, val))


def _score_credit(score: int) -> float:
    """750+ = excellent, <400 = very poor"""
    if score >= 750:
        return 1.0
    if score <= 300:
        return 0.0
    return _clamp((score - 300) / 450)


def _score_default_probability(pct: float) -> float:
    """Lower = better. <10% = great, >70% = terrible"""
    if pct <= 5:
        return 1.0
    if pct >= 80:
        return 0.0
    return _clamp(1 - (pct - 5) / 75)


def _score_dti(pct: float) -> float:
    """Debt to income. <20% = healthy, >50% = overleveraged"""
    if pct <= 15:
        return 1.0
    if pct >= 60:
        return 0.0
    return _clamp(1 - (pct - 15) / 45)


def _score_loan_to_income(ratio: float) -> float:
    """Loan amount relative to income. <0.2 = conservative, >1.0 = risky"""
    if ratio <= 0.15:
        return 1.0
    if ratio >= 1.0:
        return 0.0
    return _clamp(1 - (ratio - 0.15) / 0.85)


def _score_payment_history(missed: int, bankruptcies: int) -> float:
    """Fewer missed payments and no bankruptcies = better"""
    if bankruptcies > 0:
        return 0.1 * _clamp(1 - bankruptcies / 3)
    if missed == 0:
        return 1.0
    if missed >= 5:
        return 0.1
    return _clamp(1 - missed / 5)


def _score_income_stability(employment: str, years: float) -> float:
    """Longer employment and stable status = better"""
    emp_scores = {
        "Employed Full-Time": 0.9,
        "Business Owner": 0.7,
        "Self-Employed": 0.6,
        "Employed Part-Time": 0.5,
        "Contract/Freelance": 0.4,
        "Unemployed": 0.1,
        "Retired": 0.5,
    }
    emp_score = emp_scores.get(employment, 0.4)
    tenure_score = _clamp(years / 5)  # 5+ years = max stability
    return emp_score * 0.5 + tenure_score * 0.5


def _score_collateral(has_collateral: bool, collateral_type: str) -> float:
    """Collateral reduces risk"""
    if not has_collateral or collateral_type in ("None", "", None):
        return 0.0
    type_scores = {
        "Real Estate": 1.0,
        "Business Assets": 0.7,
        "Vehicle": 0.5,
        "Inventory": 0.4,
        "Equipment": 0.6,
        "Savings Account": 0.8,
        "Investment Portfolio": 0.8,
    }
    return type_scores.get(collateral_type, 0.3)


def _score_verification(identity: bool, income: bool) -> float:
    """Both verified = full score"""
    score = 0.0
    if identity:
        score += 0.5
    if income:
        score += 0.5
    return score


def _score_savings_buffer(savings: float, monthly_payment: float) -> float:
    """Months of savings to cover payments. 12+ = great"""
    if monthly_payment <= 0:
        return 0.5
    months_covered = savings / monthly_payment
    if months_covered >= 12:
        return 1.0
    if months_covered <= 0:
        return 0.0
    return _clamp(months_covered / 12)


def _suggest_rate(risk_score: int, base_rate: float) -> float:
    """Suggest max interest rate based on risk. Higher risk = higher rate."""
    if risk_score >= 75:
        return round(min(base_rate * 1.0, 12.0), 2)
    elif risk_score >= 60:
        return round(min(base_rate * 1.2, 18.0), 2)
    elif risk_score >= 45:
        return round(min(base_rate * 1.5, 25.0), 2)
    elif risk_score >= 25:
        return round(min(base_rate * 2.0, 35.0), 2)
    else:
        return round(min(base_rate * 3.0, 45.0), 2)


def score_peer(data: dict) -> PeerRiskResult:
    """
    Score a P2P / peer listing. Accepts a dict with borrower fields.
    Returns a PeerRiskResult with 0-100 score, grade, recommendation, and flags.
    """
    flags = []

    # Parse booleans if they come as strings
    collateral_provided = data.get("collateral_provided", False)
    if isinstance(collateral_provided, str):
        collateral_provided = collateral_provided.lower() == "true"

    verified_identity = data.get("verified_identity", False)
    if isinstance(verified_identity, str):
        verified_identity = verified_identity.lower() == "true"

    verified_income = data.get("verified_income", False)
    if isinstance(verified_income, str):
        verified_income = verified_income.lower() == "true"

    previous_default = data.get("previous_loan_default", False)
    if isinstance(previous_default, str):
        previous_default = previous_default.lower() == "true"

    # Calculate feature scores
    feature_scores = {
        "credit_score": _score_credit(data.get("credit_score", 500)),
        "default_probability": _score_default_probability(data.get("default_probability_pct", 50)),
        "debt_to_income": _score_dti(data.get("debt_to_income_ratio_pct", 30)),
        "loan_to_income": _score_loan_to_income(data.get("loan_to_income_ratio", 0.5)),
        "payment_history": _score_payment_history(
            data.get("missed_payments_last_2yrs", 0),
            data.get("bankruptcies_on_record", 0)
        ),
        "income_stability": _score_income_stability(
            data.get("employment_status", "Unknown"),
            data.get("years_employed", 0)
        ),
        "collateral": _score_collateral(
            collateral_provided,
            data.get("collateral_type", "None")
        ),
        "verification": _score_verification(verified_identity, verified_income),
        "savings_buffer": _score_savings_buffer(
            data.get("savings_usd", 0),
            data.get("monthly_payment_usd", 1)
        ),
    }

    # Weighted composite
    composite = sum(feature_scores[k] * WEIGHTS[k] for k in WEIGHTS)
    risk_score = int(round(composite * 100))
    risk_score = max(1, min(99, risk_score))

    # ── Generate flags ────────────────────────────────────────────────────────
    credit = data.get("credit_score", 500)
    if credit < 400:
        flags.append({"severity": "critical", "message": f"Very poor credit score ({credit})"})
    elif credit < 500:
        flags.append({"severity": "warning", "message": f"Below-average credit score ({credit})"})

    default_prob = data.get("default_probability_pct", 0)
    if default_prob > 60:
        flags.append({"severity": "critical", "message": f"Default probability extremely high at {default_prob:.1f}%"})
    elif default_prob > 40:
        flags.append({"severity": "warning", "message": f"Elevated default probability at {default_prob:.1f}%"})

    dti = data.get("debt_to_income_ratio_pct", 0)
    if dti > 40:
        flags.append({"severity": "critical", "message": f"Debt-to-income ratio dangerously high at {dti:.1f}%"})
    elif dti > 25:
        flags.append({"severity": "warning", "message": f"High debt-to-income ratio at {dti:.1f}%"})

    missed = data.get("missed_payments_last_2yrs", 0)
    if missed >= 3:
        flags.append({"severity": "critical", "message": f"{missed} missed payments in last 2 years"})
    elif missed >= 1:
        flags.append({"severity": "warning", "message": f"{missed} missed payment(s) in last 2 years"})

    bankruptcies = data.get("bankruptcies_on_record", 0)
    if bankruptcies > 0:
        flags.append({"severity": "critical", "message": f"{bankruptcies} bankruptcy/bankruptcies on record"})

    if previous_default:
        flags.append({"severity": "critical", "message": "Previous loan default on record"})

    if not verified_identity:
        flags.append({"severity": "warning", "message": "Identity not verified"})

    if not verified_income:
        flags.append({"severity": "warning", "message": "Income not verified"})

    if not collateral_provided:
        flags.append({"severity": "info", "message": "No collateral provided — unsecured loan"})

    savings = data.get("savings_usd", 0)
    monthly = data.get("monthly_payment_usd", 1)
    if monthly > 0 and savings / monthly < 3:
        flags.append({"severity": "warning", "message": f"Savings cover only {savings / monthly:.1f} months of payments"})

    # ── Determine grade and recommendation ────────────────────────────────────
    if risk_score >= 75:
        risk_grade = "A \u2013 Low Risk"
        recommendation = "Lend"
    elif risk_score >= 55:
        risk_grade = "B \u2013 Moderate Risk"
        recommendation = "Lend with Caution"
    elif risk_score >= 35:
        risk_grade = "C \u2013 High Risk"
        recommendation = "Avoid"
    elif risk_score >= 20:
        risk_grade = "D \u2013 Very High Risk"
        recommendation = "Do Not Lend"
    else:
        risk_grade = "F \u2013 Extreme Risk"
        recommendation = "Do Not Lend"

    # Suggested max rate
    offered_rate = data.get("interest_rate_offered_pct", 15.0)
    max_rate = _suggest_rate(risk_score, offered_rate)

    return PeerRiskResult(
        risk_score=risk_score,
        risk_grade=risk_grade,
        recommendation=recommendation,
        max_suggested_rate=max_rate,
        flags=flags,
        feature_scores={k: round(v, 3) for k, v in feature_scores.items()},
    )


def batch_score_peers(df: pd.DataFrame) -> list[PeerRiskResult]:
    """Score an entire DataFrame of P2P borrowers"""
    results = []
    for _, row in df.iterrows():
        results.append(score_peer(row.to_dict()))
    return results
