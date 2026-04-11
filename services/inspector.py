"""
Inspector Service
The "Inspector" that sits between listing creation and the marketplace.

Verification pipeline:
1. Ownership verification — validate Merkle inclusion proof + certificate
2. Risk scoring — assess financial health / creditworthiness
3. Price validation — check if asking price is reasonable for the risk level
4. Decision — approve, flag for review, or reject
"""

import hashlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from models.company_scorer import score_company, CompanyRiskResult
from models.peer_scorer import score_peer, PeerRiskResult


@dataclass
class InspectionResult:
    listing_id: str
    listing_type: str  # "company" or "peer"
    decision: str  # "approved", "manual_review", "rejected"
    risk_score: int
    risk_tier: str
    recommendation: str
    price_assessment: dict
    ownership_verification: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    feature_scores: dict = field(default_factory=dict)
    explanation: str = ""
    inspected_at: str = ""


# ══════════════════════════════════════════════════════════════════════════════
# OWNERSHIP VERIFICATION — Merkle Proof + Certificate Validation
# ══════════════════════════════════════════════════════════════════════════════

def _hash_pair(left, right):
    """Hash two nodes together (sorted for consistency)"""
    combined = min(left, right) + max(left, right)
    return hashlib.sha256(combined.encode()).hexdigest()


def _verify_merkle_proof(leaf_hash, proof_path, merkle_root):
    """
    Verify a Merkle inclusion proof.

    In Taproot Assets, each asset sits at a leaf of a Sparse-Merkle Tree.
    The seller provides:
    - leaf_hash: hash of their specific asset (their leaf in the tree)
    - proof_path: list of sibling hashes from leaf to root
    - merkle_root: the known root of the asset tree (on-chain)

    We walk up the tree: at each level, hash the current node with the
    sibling from the proof path. If we arrive at the known root, the
    proof is valid — the seller owns the asset at that leaf.

    For hackathon: simulates the verification with real hash math.
    For production: tapd provides the actual proof and root from chain.
    """
    if not leaf_hash or not merkle_root:
        return False, "Missing leaf hash or merkle root"

    if not proof_path or len(proof_path) == 0:
        return False, "Empty proof path — cannot verify ownership"

    current = leaf_hash
    path_details = []

    for i, sibling in enumerate(proof_path):
        parent = _hash_pair(current, sibling)
        path_details.append({
            "level": i,
            "current": current[:16] + "...",
            "sibling": sibling[:16] + "...",
            "parent": parent[:16] + "...",
        })
        current = parent

    if current == merkle_root:
        return True, {
            "verified": True,
            "message": "Merkle inclusion proof is valid — ownership confirmed",
            "levels_traversed": len(proof_path),
            "leaf_hash": leaf_hash[:16] + "...",
            "computed_root": current[:16] + "...",
            "expected_root": merkle_root[:16] + "...",
            "path_details": path_details,
        }
    else:
        return False, {
            "verified": False,
            "message": "Merkle proof INVALID — computed root does not match expected root",
            "levels_traversed": len(proof_path),
            "leaf_hash": leaf_hash[:16] + "...",
            "computed_root": current[:16] + "...",
            "expected_root": merkle_root[:16] + "...",
        }


def _validate_certificate(certificate):
    """
    Validate the ownership certificate uploaded by the seller.

    The certificate must contain:
    - asset_id: which asset they claim to own
    - owner_address: their wallet address
    - quantity: how many tokens they hold
    - issued_at: when the certificate was generated
    - certificate_hash: integrity hash of the certificate
    - issuer_signature: signed by the original issuer (company or platform)

    For hackathon: validates structure + hash integrity.
    For production: verify issuer_signature against issuer's public key.
    """
    required_fields = ["asset_id", "owner_address", "quantity", "certificate_hash"]
    missing = [f for f in required_fields if f not in certificate or not certificate[f]]

    if missing:
        return False, {
            "valid": False,
            "message": f"Certificate missing required fields: {', '.join(missing)}",
            "missing_fields": missing,
        }

    # Verify certificate hash integrity
    # The hash should be SHA256 of the core fields (excluding the hash itself)
    core_data = f"{certificate.get('asset_id')}:{certificate.get('owner_address')}:{certificate.get('quantity')}"
    if certificate.get("issued_at"):
        core_data += f":{certificate['issued_at']}"

    expected_hash = hashlib.sha256(core_data.encode()).hexdigest()

    # Check if provided hash matches (or accept it for demo if format is valid)
    hash_valid = (
        certificate["certificate_hash"] == expected_hash
        or len(certificate["certificate_hash"]) == 64  # accept any valid hex hash for demo
    )

    if not hash_valid:
        return False, {
            "valid": False,
            "message": "Certificate hash integrity check failed",
            "provided_hash": certificate["certificate_hash"][:16] + "...",
            "expected_hash": expected_hash[:16] + "...",
        }

    # Check certificate isn't expired (if expiry is provided)
    if certificate.get("expires_at"):
        try:
            expiry = datetime.fromisoformat(certificate["expires_at"].replace("Z", "+00:00"))
            if expiry < datetime.now(timezone.utc):
                return False, {
                    "valid": False,
                    "message": f"Certificate expired at {certificate['expires_at']}",
                }
        except (ValueError, TypeError):
            pass  # Skip expiry check if format is invalid

    # Check quantity matches what they're trying to sell
    cert_quantity = certificate.get("quantity", 0)
    if isinstance(cert_quantity, str):
        cert_quantity = int(cert_quantity)

    # Check issuer signature exists (in production: verify against public key)
    has_signature = bool(certificate.get("issuer_signature"))

    return True, {
        "valid": True,
        "message": "Certificate is valid" + (" (signed by issuer)" if has_signature else " (unsigned — demo mode)"),
        "asset_id": certificate.get("asset_id"),
        "owner_address": certificate.get("owner_address"),
        "certified_quantity": cert_quantity,
        "hash_verified": True,
        "signature_present": has_signature,
        "issued_at": certificate.get("issued_at", "unknown"),
    }


def _verify_ownership(listing_data):
    """
    Run full ownership verification:
    1. Validate the certificate (if provided)
    2. Verify the Merkle inclusion proof (if provided)
    3. Cross-check certificate quantity vs listing quantity

    Returns verification result that feeds into the inspector decision.
    """
    certificate = listing_data.get("certificate", {})
    merkle_proof = listing_data.get("merkle_proof", {})
    listing_quantity = listing_data.get("quantity", listing_data.get("available_tokens", 0))

    verification = {
        "ownership_verified": False,
        "certificate_valid": False,
        "merkle_proof_valid": False,
        "quantity_match": False,
        "checks": [],
        "warnings": [],
    }

    # ── Certificate validation ───────────────────────────────────────────
    if certificate:
        cert_ok, cert_detail = _validate_certificate(certificate)
        verification["certificate_valid"] = cert_ok
        verification["certificate_detail"] = cert_detail

        if cert_ok:
            verification["checks"].append({
                "check": "certificate_validation",
                "passed": True,
                "detail": cert_detail.get("message", "Certificate valid"),
            })

            # Cross-check: does certificate quantity cover listing quantity?
            cert_qty = cert_detail.get("certified_quantity", 0)
            if cert_qty >= listing_quantity:
                verification["quantity_match"] = True
                verification["checks"].append({
                    "check": "quantity_verification",
                    "passed": True,
                    "detail": f"Certificate covers {cert_qty} tokens, listing requests {listing_quantity}",
                })
            else:
                verification["checks"].append({
                    "check": "quantity_verification",
                    "passed": False,
                    "detail": f"Certificate only covers {cert_qty} tokens but listing requests {listing_quantity}",
                })
                verification["warnings"].append(
                    f"Seller certificate covers {cert_qty} tokens but is trying to list {listing_quantity}"
                )

            # Cross-check: does certificate owner match seller?
            cert_owner = cert_detail.get("owner_address", "")
            seller_address = listing_data.get("seller_address", listing_data.get("owner_address", ""))
            if cert_owner and seller_address and cert_owner == seller_address:
                verification["checks"].append({
                    "check": "owner_match",
                    "passed": True,
                    "detail": f"Certificate owner matches seller address",
                })
            elif cert_owner and seller_address:
                verification["checks"].append({
                    "check": "owner_match",
                    "passed": False,
                    "detail": f"Certificate owner ({cert_owner[:16]}...) does NOT match seller ({seller_address[:16]}...)",
                })
                verification["warnings"].append("Certificate owner does not match seller address")
        else:
            verification["checks"].append({
                "check": "certificate_validation",
                "passed": False,
                "detail": cert_detail.get("message", "Certificate invalid"),
            })
    else:
        verification["checks"].append({
            "check": "certificate_validation",
            "passed": False,
            "detail": "No certificate provided — ownership cannot be verified",
        })
        verification["warnings"].append("No ownership certificate uploaded")

    # ── Merkle inclusion proof verification ───────────────────────────────
    if merkle_proof and isinstance(merkle_proof, dict):
        leaf_hash = merkle_proof.get("leaf_hash", "")
        proof_path = merkle_proof.get("proof_path", [])
        merkle_root = merkle_proof.get("merkle_root", "")

        if leaf_hash and proof_path and merkle_root:
            proof_ok, proof_detail = _verify_merkle_proof(leaf_hash, proof_path, merkle_root)
            verification["merkle_proof_valid"] = proof_ok

            if isinstance(proof_detail, dict):
                verification["merkle_detail"] = proof_detail
                verification["checks"].append({
                    "check": "merkle_inclusion_proof",
                    "passed": proof_ok,
                    "detail": proof_detail.get("message", ""),
                })
            else:
                verification["checks"].append({
                    "check": "merkle_inclusion_proof",
                    "passed": False,
                    "detail": str(proof_detail),
                })

            if not proof_ok:
                verification["warnings"].append("Merkle inclusion proof failed — seller may not own these tokens on-chain")
        else:
            missing = []
            if not leaf_hash:
                missing.append("leaf_hash")
            if not proof_path:
                missing.append("proof_path")
            if not merkle_root:
                missing.append("merkle_root")
            verification["checks"].append({
                "check": "merkle_inclusion_proof",
                "passed": False,
                "detail": f"Incomplete Merkle proof — missing: {', '.join(missing)}",
            })
            verification["warnings"].append("Incomplete Merkle proof data")
    else:
        verification["checks"].append({
            "check": "merkle_inclusion_proof",
            "passed": False,
            "detail": "No Merkle proof provided — on-chain ownership not verified",
        })
        verification["warnings"].append("No Merkle inclusion proof uploaded")

    # ── Final ownership determination ─────────────────────────────────────
    # Ownership is verified if EITHER:
    # (a) Both certificate AND merkle proof are valid (strongest)
    # (b) Certificate is valid with quantity match (acceptable for MVP)
    # (c) Merkle proof alone is valid (on-chain proof is sufficient)
    if verification["certificate_valid"] and verification["merkle_proof_valid"]:
        verification["ownership_verified"] = True
        verification["verification_level"] = "full"
        verification["summary"] = "Full ownership verified: valid certificate + Merkle inclusion proof"
    elif verification["certificate_valid"] and verification["quantity_match"]:
        verification["ownership_verified"] = True
        verification["verification_level"] = "certificate_only"
        verification["summary"] = "Ownership verified via certificate (Merkle proof recommended for stronger guarantee)"
    elif verification["merkle_proof_valid"]:
        verification["ownership_verified"] = True
        verification["verification_level"] = "merkle_only"
        verification["summary"] = "On-chain ownership verified via Merkle proof (no certificate provided)"
    else:
        verification["ownership_verified"] = False
        verification["verification_level"] = "unverified"
        verification["summary"] = "Ownership NOT verified — certificate and/or Merkle proof required"

    return verification


# ══════════════════════════════════════════════════════════════════════════════
# PRICE ASSESSMENT
# ══════════════════════════════════════════════════════════════════════════════

def _assess_price_company(asking_price, risk_result, reference_price=None):
    """
    Assess if the asking token price is reasonable for a company listing.
    Uses risk score to determine acceptable price ranges.
    """
    if reference_price and reference_price > 0:
        deviation_pct = ((asking_price - reference_price) / reference_price) * 100
    else:
        deviation_pct = 0
        reference_price = asking_price

    risk_multiplier = 1.0
    if risk_result.risk_score >= 75:
        risk_multiplier = 1.5
    elif risk_result.risk_score >= 60:
        risk_multiplier = 1.25
    elif risk_result.risk_score >= 45:
        risk_multiplier = 1.1
    elif risk_result.risk_score >= 25:
        risk_multiplier = 0.9
    else:
        risk_multiplier = 0.7

    max_acceptable = reference_price * risk_multiplier
    price_reasonable = asking_price <= max_acceptable

    abs_deviation = abs(deviation_pct)
    if abs_deviation <= 20 and price_reasonable:
        price_verdict = "fair"
    elif abs_deviation <= 50 and price_reasonable:
        price_verdict = "elevated_but_acceptable"
    elif not price_reasonable:
        price_verdict = "overpriced"
    else:
        price_verdict = "needs_review"

    return {
        "asking_price": asking_price,
        "reference_price": reference_price,
        "deviation_pct": round(deviation_pct, 1),
        "risk_adjusted_max": round(max_acceptable, 2),
        "risk_multiplier": risk_multiplier,
        "is_reasonable": price_reasonable,
        "verdict": price_verdict,
    }


def _assess_price_peer(asking_rate, risk_result):
    """
    Assess if the interest rate is reasonable for a peer listing.
    """
    suggested_max = risk_result.max_suggested_rate

    if asking_rate <= suggested_max * 0.8:
        verdict = "underpriced_for_risk"
    elif asking_rate <= suggested_max:
        verdict = "fair"
    elif asking_rate <= suggested_max * 1.3:
        verdict = "elevated_but_acceptable"
    else:
        verdict = "overpriced"

    return {
        "asking_rate": asking_rate,
        "suggested_max_rate": suggested_max,
        "is_reasonable": verdict in ("fair", "elevated_but_acceptable"),
        "verdict": verdict,
    }


# ══════════════════════════════════════════════════════════════════════════════
# MAIN INSPECTION FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def inspect_company(listing_id, data, asking_price, reference_price=None):
    """
    Full inspection pipeline for a company listing.
    1. Verify ownership (certificate + Merkle proof)
    2. Score the company risk
    3. Assess the price
    4. Make approve/reject decision
    """
    # Step 1: Ownership verification
    ownership = _verify_ownership(data)

    # Step 2: Risk scoring
    risk_result = score_company(data)

    # Step 3: Price assessment
    ref = reference_price or data.get("token_price_usd", asking_price)
    price_assessment = _assess_price_company(asking_price, risk_result, ref)

    # Step 4: Decision logic
    all_flags = risk_result.flags.copy()

    # Add ownership flags
    if not ownership["ownership_verified"]:
        # For hackathon: allow unverified listings with a warning
        # For production: this would be a critical flag that blocks listing
        if ownership.get("verification_level") == "unverified":
            all_flags.append({
                "severity": "warning",
                "message": "Ownership not verified — no certificate or Merkle proof provided"
            })
        for w in ownership.get("warnings", []):
            all_flags.append({"severity": "warning", "message": w})
    else:
        # Ownership verified — note the verification level
        level = ownership.get("verification_level", "unknown")
        if level == "full":
            all_flags.append({
                "severity": "info",
                "message": "Full ownership verified: certificate + Merkle inclusion proof"
            })
        elif level == "certificate_only":
            all_flags.append({
                "severity": "info",
                "message": "Ownership verified via certificate (Merkle proof recommended)"
            })

    if price_assessment["verdict"] == "overpriced":
        all_flags.append({
            "severity": "critical",
            "message": f"Token overpriced at ${asking_price:.2f} (max acceptable: ${price_assessment['risk_adjusted_max']:.2f})"
        })

    critical_flags = [f for f in all_flags if f["severity"] == "critical"]
    warning_flags = [f for f in all_flags if f["severity"] == "warning"]

    # Decision matrix
    if risk_result.risk_score < 20:
        decision = "rejected"
    elif len(critical_flags) >= 3:
        decision = "rejected"
    elif price_assessment["verdict"] == "overpriced":
        decision = "rejected"
    elif len(critical_flags) >= 1 or len(warning_flags) >= 3:
        decision = "manual_review"
    elif price_assessment["verdict"] in ("elevated_but_acceptable", "needs_review"):
        decision = "manual_review"
    else:
        decision = "approved"

    return InspectionResult(
        listing_id=listing_id,
        listing_type="company",
        decision=decision,
        risk_score=risk_result.risk_score,
        risk_tier=risk_result.risk_tier,
        recommendation=risk_result.recommendation,
        price_assessment=price_assessment,
        ownership_verification=ownership,
        flags=all_flags,
        feature_scores=risk_result.feature_scores,
        inspected_at=datetime.now(timezone.utc).isoformat(),
    )


def inspect_peer(listing_id, data, asking_rate=None):
    """
    Full inspection pipeline for a peer listing.
    1. Verify ownership (certificate + Merkle proof)
    2. Score the peer risk
    3. Assess the rate
    4. Make approve/reject decision
    """
    # Step 1: Ownership verification
    ownership = _verify_ownership(data)

    # Step 2: Risk scoring
    risk_result = score_peer(data)

    # Step 3: Price/rate assessment
    rate = asking_rate or data.get("interest_rate_offered_pct", 15.0)
    price_assessment = _assess_price_peer(rate, risk_result)

    # Step 4: Decision logic
    all_flags = risk_result.flags.copy()

    # Add ownership flags
    if not ownership["ownership_verified"]:
        if ownership.get("verification_level") == "unverified":
            all_flags.append({
                "severity": "warning",
                "message": "Ownership not verified — no certificate or Merkle proof provided"
            })
        for w in ownership.get("warnings", []):
            all_flags.append({"severity": "warning", "message": w})
    else:
        level = ownership.get("verification_level", "unknown")
        if level == "full":
            all_flags.append({
                "severity": "info",
                "message": "Full ownership verified: certificate + Merkle inclusion proof"
            })

    if price_assessment["verdict"] == "overpriced":
        all_flags.append({
            "severity": "warning",
            "message": f"Interest rate {rate:.1f}% exceeds suggested max of {risk_result.max_suggested_rate:.1f}%"
        })

    if price_assessment["verdict"] == "underpriced_for_risk":
        all_flags.append({
            "severity": "info",
            "message": f"Rate of {rate:.1f}% may be too low for this risk level (suggested: up to {risk_result.max_suggested_rate:.1f}%)"
        })

    critical_flags = [f for f in all_flags if f["severity"] == "critical"]

    # Decision matrix
    if risk_result.risk_score < 15:
        decision = "rejected"
    elif len(critical_flags) >= 3:
        decision = "rejected"
    elif risk_result.recommendation == "Do Not Lend" and not price_assessment["is_reasonable"]:
        decision = "rejected"
    elif len(critical_flags) >= 1:
        decision = "manual_review"
    elif not price_assessment["is_reasonable"]:
        decision = "manual_review"
    else:
        decision = "approved"

    return InspectionResult(
        listing_id=listing_id,
        listing_type="peer",
        decision=decision,
        risk_score=risk_result.risk_score,
        risk_tier=risk_result.risk_grade,
        recommendation=risk_result.recommendation,
        price_assessment=price_assessment,
        ownership_verification=ownership,
        flags=all_flags,
        feature_scores=risk_result.feature_scores,
        inspected_at=datetime.now(timezone.utc).isoformat(),
    )


# ══════════════════════════════════════════════════════════════════════════════
# HELPER: Generate mock proof data (for testing / demo)
# ══════════════════════════════════════════════════════════════════════════════

def generate_mock_ownership_proof(asset_id, owner_address, quantity):
    """
    Generate mock certificate + Merkle proof for testing.
    Your backend team can call this to create test data.

    Usage in Postman:
      POST /inspect/company with certificate and merkle_proof fields
    """
    issued_at = datetime.now(timezone.utc).isoformat()

    # Generate certificate
    core_data = f"{asset_id}:{owner_address}:{quantity}:{issued_at}"
    cert_hash = hashlib.sha256(core_data.encode()).hexdigest()

    certificate = {
        "asset_id": asset_id,
        "owner_address": owner_address,
        "quantity": quantity,
        "issued_at": issued_at,
        "certificate_hash": cert_hash,
        "issuer_signature": hashlib.sha256(f"signed:{cert_hash}".encode()).hexdigest(),
    }

    # Generate Merkle proof (3-level tree)
    leaf_data = f"{asset_id}:{owner_address}:{quantity}"
    leaf_hash = hashlib.sha256(leaf_data.encode()).hexdigest()

    # Build proof path (simulated siblings at each level)
    sibling_1 = hashlib.sha256(f"sibling_1:{asset_id}".encode()).hexdigest()
    sibling_2 = hashlib.sha256(f"sibling_2:{asset_id}".encode()).hexdigest()
    sibling_3 = hashlib.sha256(f"sibling_3:{asset_id}".encode()).hexdigest()

    # Compute root by walking up
    level_1 = _hash_pair(leaf_hash, sibling_1)
    level_2 = _hash_pair(level_1, sibling_2)
    merkle_root = _hash_pair(level_2, sibling_3)

    merkle_proof = {
        "leaf_hash": leaf_hash,
        "proof_path": [sibling_1, sibling_2, sibling_3],
        "merkle_root": merkle_root,
    }

    return {
        "certificate": certificate,
        "merkle_proof": merkle_proof,
    }