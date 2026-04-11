"""
LLM Explainer Service
Generates natural language investment analysis from risk assessment data.
Uses Google Gemini via REST API (no SDK needed — just httpx).
Falls back to template-based explanations if no API key is configured.
"""

import os
import json
import httpx
from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


def _build_company_prompt(data, inspection):
    return f"""You are an AI investment analyst for a tokenized equity marketplace. 
Analyze this startup listing and provide a concise 3-4 sentence investment brief.

STARTUP DATA:
- Company: {data.get('company_name', 'Unknown')}
- Sector: {data.get('sector', 'Unknown')}
- Location: {data.get('hq_city', '')}, {data.get('hq_country', '')}
- Stage: {data.get('funding_stage', 'Unknown')}
- Valuation: ${data.get('current_valuation_usd', 0):,.0f}
- Revenue: ${data.get('annual_revenue_usd', 0):,.0f} (Growth: {data.get('revenue_growth_yoy_pct', 0):.1f}% YoY)
- Gross Margin: {data.get('gross_margin_pct', 0):.1f}%
- Runway: {data.get('runway_months', 0):.1f} months
- Burn Rate: ${data.get('monthly_burn_rate_usd', 0):,.0f}/month
- Churn: {data.get('churn_rate_pct', 0):.1f}%
- NPS: {data.get('nps_score', 0)}
- Lead Investor: {data.get('lead_investor', 'None')}
- Token Price: ${data.get('token_price_usd', 0):.2f}

RISK ASSESSMENT:
- Risk Score: {inspection.get('risk_score', 0)}/100
- Risk Tier: {inspection.get('risk_tier', '')}
- Recommendation: {inspection.get('recommendation', '')}
- Decision: {inspection.get('decision', '')}
- Flags: {json.dumps(inspection.get('flags', []))}

Write a direct, professional investment brief (3-4 sentences). Start with the key strength or weakness. 
Mention specific numbers. End with the recommendation. No hedging language like "it's important to note".
Do NOT use bullet points. Write in flowing prose."""


def _build_peer_prompt(data, inspection):
    return f"""You are an AI credit analyst for a P2P lending marketplace built on Bitcoin/Lightning Network.
Analyze this borrower listing and provide a concise 3-4 sentence lending assessment.

BORROWER DATA:
- Name: {data.get('borrower_name', 'Unknown')}
- Age: {data.get('age', 0)}, Location: {data.get('hq_city', '')}, {data.get('hq_country', '')}
- Employment: {data.get('employment_status', 'Unknown')} ({data.get('years_employed', 0):.1f} years)
- Annual Income: ${data.get('annual_income_usd', 0):,.0f}
- Existing Debt: ${data.get('existing_debt_usd', 0):,.0f}
- Savings: ${data.get('savings_usd', 0):,.0f}
- Loan Requested: ${data.get('loan_amount_requested_usd', 0):,.0f} for {data.get('loan_purpose', 'Unknown')}
- Loan Term: {data.get('loan_term_months', 0)} months at {data.get('interest_rate_offered_pct', 0):.1f}%
- Credit Score: {data.get('credit_score', 0)}
- Debt-to-Income: {data.get('debt_to_income_ratio_pct', 0):.1f}%
- Missed Payments (2yr): {data.get('missed_payments_last_2yrs', 0)}
- Default Probability: {data.get('default_probability_pct', 0):.1f}%
- Collateral: {data.get('collateral_type', 'None')}
- Identity Verified: {data.get('verified_identity', False)}
- Income Verified: {data.get('verified_income', False)}

RISK ASSESSMENT:
- Risk Score: {inspection.get('risk_score', 0)}/100
- Risk Grade: {inspection.get('risk_tier', '')}
- Recommendation: {inspection.get('recommendation', '')}
- Decision: {inspection.get('decision', '')}
- Flags: {json.dumps(inspection.get('flags', []))}

Write a direct, professional lending assessment (3-4 sentences). Start with the key risk factor.
Mention specific numbers. End with whether to lend and at what terms. No hedging language.
Do NOT use bullet points. Write in flowing prose."""


# ── Gemini via REST API ──────────────────────────────────────────────────────

async def generate_explanation_gemini(prompt):
    """Call Gemini API directly via REST — no SDK needed, just httpx"""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{LLM_MODEL}:generateContent?key={GEMINI_API_KEY}"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "maxOutputTokens": 300,
                "temperature": 0.7,
            }
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()

            return "[Gemini returned empty response]"

    except httpx.HTTPStatusError as e:
        return f"[Gemini API error {e.response.status_code}: {e.response.text[:100]}]"
    except Exception as e:
        return f"[Gemini unavailable: {str(e)[:80]}]"


# ── Template fallback ────────────────────────────────────────────────────────

def generate_explanation_template(data, inspection, listing_type):
    """Fallback when no API key is configured — uses rule-based templates"""
    score = inspection.get("risk_score", 50)
    flags = inspection.get("flags", [])
    critical = [f for f in flags if f.get("severity") == "critical"]

    if listing_type == "company":
        name = data.get("company_name", "This company")
        sector = data.get("sector", "Unknown sector")
        growth = data.get("revenue_growth_yoy_pct", 0)
        runway = data.get("runway_months", 0)
        investor = data.get("lead_investor", "N/A")

        if score >= 70:
            opening = f"{name} ({sector}) demonstrates strong fundamentals with {growth:.0f}% revenue growth and {runway:.0f} months of runway."
            middle = f"Backed by {investor}, the company shows solid capital efficiency." if investor != "N/A" else "The company shows solid capital efficiency despite lacking a named lead investor."
            closing = f"AI assessment: {inspection.get('recommendation', 'Buy')} (score: {score}/100)."
        elif score >= 45:
            opening = f"{name} ({sector}) shows mixed signals with {growth:.0f}% growth but some operational concerns."
            middle = f"Key risks include: {critical[0]['message']}." if critical else "Several moderate risk factors require attention."
            closing = f"AI assessment: {inspection.get('recommendation', 'Hold')} — proceed with caution (score: {score}/100)."
        else:
            opening = f"{name} ({sector}) presents significant investment risk with a score of {score}/100."
            middle = f"Critical issues: {'; '.join(f['message'] for f in critical[:2])}." if critical else "Multiple critical risk factors detected."
            closing = f"AI assessment: {inspection.get('recommendation', 'Avoid')} — not recommended for investment."

    else:
        name = data.get("borrower_name", "This borrower")
        credit = data.get("credit_score", 0)
        default_prob = data.get("default_probability_pct", 0)
        dti = data.get("debt_to_income_ratio_pct", 0)

        if score >= 70:
            opening = f"{name} presents a low-risk lending opportunity with a credit score of {credit} and {default_prob:.0f}% default probability."
            middle = f"Debt-to-income ratio of {dti:.0f}% is within healthy bounds."
            closing = f"AI assessment: {inspection.get('recommendation', 'Lend')} (grade: {inspection.get('risk_tier', 'A')})."
        elif score >= 45:
            opening = f"{name} shows moderate credit risk with a score of {credit} and {default_prob:.0f}% default probability."
            middle = f"Debt-to-income at {dti:.0f}% warrants monitoring." if dti > 20 else "Income metrics are acceptable."
            closing = f"AI assessment: {inspection.get('recommendation', 'Lend with Caution')} — consider higher rate or collateral requirement."
        else:
            opening = f"{name} presents high lending risk with a credit score of {credit} and {default_prob:.0f}% default probability."
            middle = f"Critical issues: {'; '.join(f['message'] for f in critical[:2])}." if critical else "Multiple red flags detected in creditworthiness assessment."
            closing = f"AI assessment: {inspection.get('recommendation', 'Avoid')} — lending not recommended."

    return f"{opening} {middle} {closing}"


# ── Main entry point ─────────────────────────────────────────────────────────

async def generate_explanation(data, inspection, listing_type):
    """Uses Gemini if key is set, otherwise template fallback."""
    has_gemini = bool(GEMINI_API_KEY) and GEMINI_API_KEY != "AIzaSyBWlWVTEsKylp0o8y1MX4hkcFtxPaszqt8"

    if has_gemini:
        prompt = _build_company_prompt(data, inspection) if listing_type == "company" else _build_peer_prompt(data, inspection)
        return await generate_explanation_gemini(prompt)
    else:
        return generate_explanation_template(data, inspection, listing_type)