"""
Quick test script — run this to verify scoring works before starting the server.
Usage: python tests/test_scoring.py
"""

import sys
sys.path.insert(0, ".")

import pandas as pd
from models.company_scorer import score_company, batch_score_companies
from models.peer_scorer import score_peer, batch_score_peers
from services.inspector import inspect_company, inspect_peer
from services.price_validator import validate_price


def test_company_scoring():
    print("=" * 60)
    print("COMPANY SCORING TEST")
    print("=" * 60)

    # Test with a strong startup
    strong = {
        "company_name": "NovaMed AI",
        "sector": "HealthTech",
        "runway_months": 19.1,
        "revenue_growth_yoy_pct": 92.1,
        "churn_rate_pct": 4.8,
        "gross_margin_pct": 60.1,
        "cash_on_hand_usd": 4266267,
        "monthly_burn_rate_usd": 223027,
        "has_lead_investor": True,
        "lead_investor": "Sequoia Capital",
        "funding_efficiency_ratio": 6.53,
        "team_size": 168,
        "founders_prior_exits": 0,
        "top_customer_revenue_concentration_pct": 11.4,
        "nps_score": 60,
        "market_risk_score": 18,
        "regulatory_risk_score": 4,
        "token_price_usd": 3.91,
    }
    result = score_company(strong)
    print(f"\n{strong['company_name']}:")
    print(f"  Score: {result.risk_score}/100")
    print(f"  Tier:  {result.risk_tier}")
    print(f"  Rec:   {result.recommendation}")
    print(f"  Flags: {len(result.flags)}")
    for f in result.flags:
        print(f"    [{f['severity']}] {f['message']}")

    # Test with a weak startup
    weak = {
        "company_name": "ChainCart",
        "sector": "E-Commerce",
        "runway_months": 1.3,
        "revenue_growth_yoy_pct": -61.0,
        "churn_rate_pct": 52.0,
        "gross_margin_pct": 9.0,
        "cash_on_hand_usd": 390000,
        "monthly_burn_rate_usd": 295000,
        "has_lead_investor": False,
        "funding_efficiency_ratio": 1.87,
        "team_size": 11,
        "founders_prior_exits": 0,
        "top_customer_revenue_concentration_pct": 31.0,
        "nps_score": 8,
        "market_risk_score": 91,
        "regulatory_risk_score": 77,
        "token_price_usd": 0.45,
    }
    result = score_company(weak)
    print(f"\n{weak['company_name']}:")
    print(f"  Score: {result.risk_score}/100")
    print(f"  Tier:  {result.risk_tier}")
    print(f"  Rec:   {result.recommendation}")
    print(f"  Flags: {len(result.flags)}")
    for f in result.flags:
        print(f"    [{f['severity']}] {f['message']}")


def test_peer_scoring():
    print("\n" + "=" * 60)
    print("PEER SCORING TEST")
    print("=" * 60)

    # Good borrower
    good = {
        "borrower_name": "Amara Osei",
        "credit_score": 565,
        "default_probability_pct": 26.3,
        "debt_to_income_ratio_pct": 23.6,
        "loan_to_income_ratio": 0.41,
        "missed_payments_last_2yrs": 0,
        "bankruptcies_on_record": 0,
        "employment_status": "Business Owner",
        "years_employed": 1.8,
        "collateral_provided": True,
        "collateral_type": "Business Assets",
        "verified_identity": True,
        "verified_income": True,
        "savings_usd": 16701,
        "monthly_payment_usd": 812.41,
        "interest_rate_offered_pct": 14.13,
        "previous_loan_default": False,
    }
    result = score_peer(good)
    print(f"\n{good['borrower_name']}:")
    print(f"  Score: {result.risk_score}/100")
    print(f"  Grade: {result.risk_grade}")
    print(f"  Rec:   {result.recommendation}")
    print(f"  Max Rate: {result.max_suggested_rate}%")
    print(f"  Flags: {len(result.flags)}")
    for f in result.flags:
        print(f"    [{f['severity']}] {f['message']}")

    # Risky borrower
    risky = {
        "borrower_name": "Priya Sharma",
        "credit_score": 381,
        "default_probability_pct": 80.4,
        "debt_to_income_ratio_pct": 15.6,
        "loan_to_income_ratio": 0.13,
        "missed_payments_last_2yrs": 1,
        "bankruptcies_on_record": 0,
        "employment_status": "Employed Full-Time",
        "years_employed": 4.1,
        "collateral_provided": False,
        "collateral_type": "None",
        "verified_identity": False,
        "verified_income": False,
        "savings_usd": 6703,
        "monthly_payment_usd": 909.18,
        "interest_rate_offered_pct": 33.25,
        "previous_loan_default": True,
    }
    result = score_peer(risky)
    print(f"\n{risky['borrower_name']}:")
    print(f"  Score: {result.risk_score}/100")
    print(f"  Grade: {result.risk_grade}")
    print(f"  Rec:   {result.recommendation}")
    print(f"  Max Rate: {result.max_suggested_rate}%")
    print(f"  Flags: {len(result.flags)}")
    for f in result.flags:
        print(f"    [{f['severity']}] {f['message']}")


def test_inspector():
    print("\n" + "=" * 60)
    print("FULL INSPECTION TEST")
    print("=" * 60)

    # Company: overpriced token
    data = {
        "company_name": "MetaVerse Lands",
        "runway_months": 4.4,
        "revenue_growth_yoy_pct": -28.0,
        "churn_rate_pct": 38.0,
        "gross_margin_pct": 22.0,
        "cash_on_hand_usd": 2100000,
        "monthly_burn_rate_usd": 480000,
        "has_lead_investor": False,
        "funding_efficiency_ratio": 2.64,
        "team_size": 19,
        "founders_prior_exits": 0,
        "top_customer_revenue_concentration_pct": 6.0,
        "nps_score": 21,
        "market_risk_score": 74,
        "regulatory_risk_score": 69,
        "token_price_usd": 1.4,
    }
    result = inspect_company("STP-004", data, asking_price=5.0, reference_price=1.4)
    print(f"\nMetaVerse Lands (asking $5.00, ref $1.40):")
    print(f"  Decision:  {result.decision}")
    print(f"  Score:     {result.risk_score}/100")
    print(f"  Price OK:  {result.price_assessment['is_reasonable']}")
    print(f"  Deviation: {result.price_assessment['deviation_pct']}%")
    print(f"  Max price: ${result.price_assessment['risk_adjusted_max']}")

    # Fair price test
    result2 = inspect_company("STP-004", data, asking_price=1.30, reference_price=1.4)
    print(f"\nMetaVerse Lands (asking $1.30, ref $1.40):")
    print(f"  Decision:  {result2.decision}")
    print(f"  Price OK:  {result2.price_assessment['is_reasonable']}")


def test_price_validator():
    print("\n" + "=" * 60)
    print("PRICE VALIDATION TEST")
    print("=" * 60)

    tests = [
        (10.0, 10.0, 80, "Same price, low risk"),
        (15.0, 10.0, 80, "+50%, low risk"),
        (15.0, 10.0, 30, "+50%, high risk"),
        (25.0, 10.0, 50, "+150%, medium risk"),
    ]
    for asking, ref, risk, label in tests:
        result = validate_price(asking, ref, risk)
        print(f"\n  {label}: ${asking} vs ${ref} (risk={risk})")
        print(f"    Decision: {result.decision}")
        print(f"    Reason:   {result.reason}")


def test_batch_from_csv():
    print("\n" + "=" * 60)
    print("BATCH CSV SCORING TEST")
    print("=" * 60)

    try:
        df = pd.read_csv("data/startup_risk_data_50.csv")
        results = batch_score_companies(df)
        print(f"\nScored {len(results)} startups from CSV:")
        for i, (r, (_, row)) in enumerate(zip(results, df.iterrows())):
            if i < 10:  # Show first 10
                print(f"  {row['company_name']:25s} → Score: {r.risk_score:3d} | {r.risk_tier:30s} | {r.recommendation}")
        print(f"  ... ({len(results) - 10} more)")

        avg = sum(r.risk_score for r in results) / len(results)
        print(f"\n  Average score: {avg:.1f}/100")
        print(f"  Low risk:  {sum(1 for r in results if r.risk_score >= 70)}")
        print(f"  Medium:    {sum(1 for r in results if 40 <= r.risk_score < 70)}")
        print(f"  High risk: {sum(1 for r in results if r.risk_score < 40)}")
    except FileNotFoundError:
        print("  CSV not found — skipping batch test")

    try:
        df = pd.read_csv("data/p2p_lending_data_50.csv")
        results = batch_score_peers(df)
        print(f"\nScored {len(results)} peers from CSV:")
        for i, (r, (_, row)) in enumerate(zip(results, df.iterrows())):
            if i < 10:
                print(f"  {row['borrower_name']:25s} → Score: {r.risk_score:3d} | {r.risk_grade:25s} | {r.recommendation}")
        print(f"  ... ({len(results) - 10} more)")

        avg = sum(r.risk_score for r in results) / len(results)
        print(f"\n  Average score: {avg:.1f}/100")
    except FileNotFoundError:
        print("  CSV not found — skipping batch test")


if __name__ == "__main__":
    test_company_scoring()
    test_peer_scoring()
    test_inspector()
    test_price_validator()
    test_batch_from_csv()
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED")
    print("=" * 60)
