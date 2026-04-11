"""
Price Validator Service
Standalone price validation that can be called independently of full inspection.
Used for quick price checks and batch validation.
"""

import os
from dataclasses import dataclass

AUTO_APPROVE = float(os.getenv("AUTO_APPROVE_DEVIATION_PCT", 20))
MANUAL_REVIEW = float(os.getenv("MANUAL_REVIEW_DEVIATION_PCT", 50))
REJECT = float(os.getenv("REJECT_DEVIATION_PCT", 100))


@dataclass
class PriceValidation:
    asking_price: float
    reference_price: float
    deviation_pct: float
    decision: str  # "auto_approved", "manual_review", "rejected"
    reason: str


def validate_price(asking_price: float, reference_price: float, risk_score: int = 50) -> PriceValidation:
    """
    Quick price validation against reference.
    Risk score adjusts tolerance — higher risk = tighter tolerance.
    """
    if reference_price <= 0:
        return PriceValidation(
            asking_price=asking_price,
            reference_price=0,
            deviation_pct=0,
            decision="manual_review",
            reason="No reference price available"
        )

    deviation_pct = ((asking_price - reference_price) / reference_price) * 100
    abs_deviation = abs(deviation_pct)

    # Risk-adjusted thresholds: high risk listings get tighter price tolerance
    risk_factor = max(0.5, risk_score / 100)  # 0.5 to 1.0
    adj_auto = AUTO_APPROVE * risk_factor
    adj_review = MANUAL_REVIEW * risk_factor
    adj_reject = REJECT * risk_factor

    if abs_deviation <= adj_auto:
        decision = "auto_approved"
        reason = f"Price within {adj_auto:.0f}% tolerance (deviation: {deviation_pct:+.1f}%)"
    elif abs_deviation <= adj_review:
        decision = "manual_review"
        reason = f"Price deviation of {deviation_pct:+.1f}% requires manual review (threshold: {adj_review:.0f}%)"
    elif abs_deviation <= adj_reject:
        decision = "manual_review"
        reason = f"Significant price deviation of {deviation_pct:+.1f}% — flagged for senior review"
    else:
        decision = "rejected"
        reason = f"Price deviation of {deviation_pct:+.1f}% exceeds maximum tolerance of {adj_reject:.0f}%"

    return PriceValidation(
        asking_price=asking_price,
        reference_price=reference_price,
        deviation_pct=round(deviation_pct, 1),
        decision=decision,
        reason=reason,
    )


def validate_batch_prices(items: list[dict]) -> list[PriceValidation]:
    """
    Validate a batch of price checks.
    Each item: {"asking_price": float, "reference_price": float, "risk_score": int}
    """
    return [
        validate_price(
            item["asking_price"],
            item["reference_price"],
            item.get("risk_score", 50)
        )
        for item in items
    ]
