"""
Lightning Network Transaction Pipeline
Handles the full buy flow: invoice creation → payment routing → settlement → certificate.

For hackathon: simulates Lightning with realistic delays and data structures.
For production: swap the simulate functions with real LND/tapd gRPC calls.

Flow:
  1. Investor selects an approved listing
  2. System creates a Lightning invoice for the BTC-denominated value
  3. Edge node checks RFQ (request for quote) for asset swap pricing
  4. Investor pays the invoice
  5. Lightning routes payment through edge node
  6. Edge node swaps BTC → Taproot Asset tokens
  7. Tokens arrive in investor's wallet
  8. Certificate is generated
"""

import os
import time
import hashlib
import secrets
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional

# BTC price for conversion (in production, fetch from an oracle)
BTC_PRICE_USD = float(os.getenv("BTC_PRICE_USD", "65000"))
SATS_PER_BTC = 100_000_000


@dataclass
class LightningInvoice:
    invoice_id: str
    payment_hash: str
    payment_request: str  # bolt11 invoice string
    amount_sats: int
    amount_usd: float
    description: str
    expires_at: str
    status: str = "pending"  # pending, paid, expired, cancelled


@dataclass
class EdgeNodeQuote:
    quote_id: str
    edge_node_id: str
    asset_name: str
    asset_quantity: int
    btc_price_sats: int
    spread_pct: float
    total_sats: int
    total_usd: float
    valid_until: str
    accepted: bool = False


@dataclass
class TransactionResult:
    transaction_id: str
    status: str  # pending, routing, settling, completed, failed
    listing_id: str
    listing_type: str
    buyer_address: str
    seller_address: str
    asset_name: str
    asset_quantity: int
    # Payment details
    invoice: dict
    edge_quote: dict
    # Settlement
    payment_preimage: str = ""
    taproot_tx_hash: str = ""
    settlement_time_ms: int = 0
    # Certificate
    certificate: dict = field(default_factory=dict)
    # Timestamps
    created_at: str = ""
    completed_at: str = ""
    # Pipeline stages for frontend display
    pipeline_stages: list = field(default_factory=list)


def _generate_hash():
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def _generate_preimage():
    preimage = secrets.token_bytes(32)
    payment_hash = hashlib.sha256(preimage).hexdigest()
    return preimage.hex(), payment_hash


def _usd_to_sats(usd_amount):
    btc = usd_amount / BTC_PRICE_USD
    return int(btc * SATS_PER_BTC)


def _sats_to_usd(sats):
    btc = sats / SATS_PER_BTC
    return round(btc * BTC_PRICE_USD, 2)


# ── Stage 1: Create Lightning Invoice ────────────────────────────────────────

def create_invoice(listing_id, asset_name, quantity, price_per_unit_usd, buyer_address):
    """
    Create a Lightning invoice for the purchase.
    In production: calls lncli addinvoice via LND gRPC.
    """
    total_usd = quantity * price_per_unit_usd
    total_sats = _usd_to_sats(total_usd)

    preimage, payment_hash = _generate_preimage()

    # Simulated bolt11 invoice (in production, LND generates this)
    invoice_id = f"inv_{secrets.token_hex(8)}"
    bolt11 = f"lnbc{total_sats}n1p{secrets.token_hex(20)}"

    invoice = LightningInvoice(
        invoice_id=invoice_id,
        payment_hash=payment_hash,
        payment_request=bolt11,
        amount_sats=total_sats,
        amount_usd=total_usd,
        description=f"Buy {quantity}x {asset_name} via EquiChain (listing: {listing_id})",
        expires_at=datetime.fromtimestamp(
            time.time() + 3600, tz=timezone.utc
        ).isoformat(),
        status="pending",
    )

    return invoice, preimage


# ── Stage 2: Request Quote from Edge Node ────────────────────────────────────

def request_edge_quote(asset_name, quantity, price_per_unit_usd):
    """
    RFQ (Request for Quote) to an edge node.
    The edge node has both BTC and the Taproot Asset locked in a channel.
    It returns a price with a spread.

    In production: this is the Taproot Assets RFQ protocol over Lightning.
    """
    base_sats = _usd_to_sats(quantity * price_per_unit_usd)

    # Edge node adds a spread (0.1% - 0.5% depending on liquidity)
    spread_pct = round(0.1 + (secrets.randbelow(40) / 100), 2)  # 0.1% to 0.5%
    spread_sats = int(base_sats * spread_pct / 100)
    total_sats = base_sats + spread_sats

    quote = EdgeNodeQuote(
        quote_id=f"rfq_{secrets.token_hex(8)}",
        edge_node_id=f"edge_{secrets.token_hex(4)}",
        asset_name=asset_name,
        asset_quantity=quantity,
        btc_price_sats=base_sats,
        spread_pct=spread_pct,
        total_sats=total_sats,
        total_usd=_sats_to_usd(total_sats),
        valid_until=datetime.fromtimestamp(
            time.time() + 300, tz=timezone.utc  # 5 min validity
        ).isoformat(),
        accepted=False,
    )

    return quote


def accept_quote(quote):
    """Investor accepts the edge node's quote"""
    quote.accepted = True
    return quote


def reject_quote(quote):
    """Investor rejects — would try another edge node in production"""
    quote.accepted = False
    return quote


# ── Stage 3: Route Payment via Lightning ─────────────────────────────────────

def simulate_lightning_payment(invoice, preimage):
    """
    Simulate the Lightning payment routing.
    In production: LND handles this automatically when the invoice is paid.

    The payment hops through the network:
    Buyer → Hop 1 → Hop 2 → Edge Node → Settlement
    """
    # Simulate routing with realistic hop data
    hops = [
        {
            "hop": 1,
            "node_alias": f"node_{secrets.token_hex(3)}",
            "channel_id": secrets.token_hex(8),
            "fee_sats": secrets.randbelow(10) + 1,
            "forward_sats": invoice.amount_sats,
        },
        {
            "hop": 2,
            "node_alias": "equichain_edge_node",
            "channel_id": secrets.token_hex(8),
            "fee_sats": int(invoice.amount_sats * 0.001),  # 0.1% routing fee
            "forward_sats": invoice.amount_sats,
        },
    ]

    total_fees = sum(h["fee_sats"] for h in hops)

    payment_result = {
        "payment_hash": invoice.payment_hash,
        "payment_preimage": preimage,
        "status": "succeeded",
        "amount_sats": invoice.amount_sats,
        "fee_sats": total_fees,
        "fee_usd": _sats_to_usd(total_fees),
        "num_hops": len(hops),
        "hops": hops,
        "settlement_time_ms": secrets.randbelow(800) + 200,  # 200-1000ms
    }

    invoice.status = "paid"
    return payment_result


# ── Stage 4: Edge Node Swaps BTC → Taproot Asset ────────────────────────────

def simulate_asset_swap(quote, payment_result):
    """
    The edge node received BTC via Lightning.
    Now it sends the Taproot Asset tokens to the buyer.

    In production: tapd handles this automatically within the channel.
    The edge node's channel balance shifts:
    - BTC side: increases (received payment)
    - Asset side: decreases (sent tokens to buyer)
    """
    swap_result = {
        "swap_id": f"swap_{secrets.token_hex(8)}",
        "edge_node": quote.edge_node_id,
        "asset_sent": quote.asset_name,
        "quantity_sent": quote.asset_quantity,
        "btc_received_sats": payment_result["amount_sats"],
        "taproot_tx_hash": f"tap_{_generate_hash()}",
        "asset_proof": _generate_hash(),
        "transfer_proof": _generate_hash(),
        "status": "completed",
        "swap_time_ms": secrets.randbelow(100) + 50,  # 50-150ms
    }

    return swap_result


# ── Stage 5: Generate Certificate ────────────────────────────────────────────

def generate_transfer_certificate(transaction_id, buyer_address, seller_address,
                                   asset_name, quantity, price_usd, total_usd,
                                   payment_result, swap_result):
    """Generate a cryptographic certificate of the completed transfer"""
    cert_data = {
        "certificate_id": f"cert_{secrets.token_hex(8)}",
        "transaction_id": transaction_id,
        "type": "lightning_settlement",
        "buyer": {
            "address": buyer_address,
        },
        "seller": {
            "address": seller_address,
        },
        "asset": {
            "name": asset_name,
            "quantity": quantity,
            "price_per_unit_usd": price_usd,
            "total_usd": total_usd,
        },
        "lightning": {
            "payment_hash": payment_result["payment_hash"],
            "payment_preimage": payment_result["payment_preimage"],
            "fee_sats": payment_result["fee_sats"],
            "settlement_time_ms": payment_result["settlement_time_ms"],
            "num_hops": payment_result["num_hops"],
        },
        "taproot": {
            "tx_hash": swap_result["taproot_tx_hash"],
            "asset_proof": swap_result["asset_proof"],
            "transfer_proof": swap_result["transfer_proof"],
        },
        "certificate_hash": _generate_hash(),
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "verification": "Verify by checking the payment_preimage hashes to the payment_hash, "
                        "and the taproot_tx_hash on the Bitcoin blockchain.",
    }

    return cert_data


# ── Security Configuration ────────────────────────────────────────────────────

MAX_TRANSACTION_USD = float(os.getenv("MAX_TRANSACTION_USD", "100000"))
MAX_SINGLE_ITEM_USD = float(os.getenv("MAX_SINGLE_ITEM_USD", "50000"))
MIN_TRANSACTION_USD = float(os.getenv("MIN_TRANSACTION_USD", "0.01"))
MAX_QUANTITY_PER_ORDER = int(os.getenv("MAX_QUANTITY_PER_ORDER", "10000"))
RATE_LIMIT_PER_WALLET = int(os.getenv("RATE_LIMIT_PER_WALLET", "50"))  # per hour
BLOCKED_WALLETS = set(os.getenv("BLOCKED_WALLETS", "").split(","))

# In-memory rate limiter and transaction log (use Redis in production)
_rate_limit_store = {}  # wallet -> [timestamps]
_transaction_log = {}   # tx_id -> result (for double-spend check)
_nonce_store = set()    # used nonces for replay protection


@dataclass
class SecurityCheck:
    passed: bool
    checks_run: int
    checks_passed: int
    checks_failed: int
    details: list


def _check_rate_limit(wallet_address):
    """Prevent transaction flooding from a single wallet"""
    now = time.time()
    hour_ago = now - 3600

    if wallet_address not in _rate_limit_store:
        _rate_limit_store[wallet_address] = []

    # Clean old entries
    _rate_limit_store[wallet_address] = [
        t for t in _rate_limit_store[wallet_address] if t > hour_ago
    ]

    count = len(_rate_limit_store[wallet_address])
    if count >= RATE_LIMIT_PER_WALLET:
        return False, f"Rate limit exceeded: {count}/{RATE_LIMIT_PER_WALLET} transactions in last hour"

    _rate_limit_store[wallet_address].append(now)
    return True, f"Rate limit OK: {count + 1}/{RATE_LIMIT_PER_WALLET} this hour"


def _validate_wallet_address(address):
    """Basic wallet address validation"""
    if not address or len(address) < 10:
        return False, "Wallet address is empty or too short"
    if len(address) > 200:
        return False, "Wallet address exceeds maximum length"
    if address in BLOCKED_WALLETS:
        return False, "Wallet address is blocked"
    # Check for basic format (in production: full bech32 validation)
    if any(c in address for c in [" ", "\n", "\t", "<", ">", ";", "'"]):
        return False, "Wallet address contains invalid characters"
    return True, "Wallet address format valid"


def _check_amount_limits(quantity, price_per_unit, total_usd):
    """Prevent abnormally large or small transactions"""
    issues = []

    if total_usd > MAX_TRANSACTION_USD:
        issues.append(f"Total ${total_usd:,.2f} exceeds max ${MAX_TRANSACTION_USD:,.2f}")
    if total_usd < MIN_TRANSACTION_USD:
        issues.append(f"Total ${total_usd:,.4f} below minimum ${MIN_TRANSACTION_USD}")
    if quantity > MAX_QUANTITY_PER_ORDER:
        issues.append(f"Quantity {quantity} exceeds max {MAX_QUANTITY_PER_ORDER}")
    if quantity <= 0:
        issues.append("Quantity must be positive")
    if price_per_unit <= 0:
        issues.append("Price must be positive")
    if price_per_unit > 1000000:
        issues.append(f"Price ${price_per_unit:,.2f} is suspiciously high")

    if issues:
        return False, "; ".join(issues)
    return True, f"Amount checks passed: {quantity}x @ ${price_per_unit:.2f} = ${total_usd:.2f}"


def _check_self_trading(buyer_address, seller_address):
    """Prevent wash trading (buying from yourself)"""
    if buyer_address == seller_address:
        return False, "Self-trading detected: buyer and seller are the same wallet"
    # Check for similar addresses (potential sybil)
    if buyer_address[:20] == seller_address[:20]:
        return False, "Suspicious: buyer and seller addresses share common prefix"
    return True, "No self-trading detected"


def _generate_transaction_nonce():
    """Generate unique nonce for replay protection"""
    nonce = secrets.token_hex(16)
    if nonce in _nonce_store:
        # Astronomically unlikely but handle it
        nonce = secrets.token_hex(16)
    _nonce_store.add(nonce)
    # Cleanup old nonces (keep last 10000)
    if len(_nonce_store) > 10000:
        _nonce_store.clear()
    return nonce


def _verify_htlc_preimage(preimage_hex, payment_hash):
    """Verify that the preimage actually hashes to the payment hash (HTLC security)"""
    try:
        preimage_bytes = bytes.fromhex(preimage_hex)
        computed_hash = hashlib.sha256(preimage_bytes).hexdigest()
        if computed_hash == payment_hash:
            return True, "HTLC preimage verification passed"
        else:
            return False, f"HTLC preimage mismatch: expected {payment_hash[:16]}..., got {computed_hash[:16]}..."
    except Exception as e:
        return False, f"HTLC verification error: {str(e)[:50]}"


def _check_double_spend(listing_id, buyer_address, quantity):
    """Check if this exact transaction was already processed"""
    key = f"{listing_id}:{buyer_address}:{quantity}"
    for tx_id, tx in _transaction_log.items():
        if tx.get("key") == key and tx.get("status") == "completed":
            elapsed = time.time() - tx.get("timestamp", 0)
            if elapsed < 60:  # Within last 60 seconds
                return False, f"Duplicate transaction detected: same listing+buyer+quantity completed {elapsed:.0f}s ago (tx: {tx_id})"
    return True, "No duplicate transaction detected"


def run_security_checks(
    buyer_address, seller_address, listing_id,
    quantity, price_per_unit_usd, risk_score
):
    """
    Run all security checks BEFORE the transaction enters the Lightning pipeline.
    Returns SecurityCheck with pass/fail and details for each check.
    """
    total_usd = quantity * price_per_unit_usd
    checks = []
    all_passed = True

    # 1. Wallet validation
    ok, msg = _validate_wallet_address(buyer_address)
    checks.append({"check": "wallet_validation", "passed": ok, "detail": msg})
    if not ok:
        all_passed = False

    # 2. Rate limiting
    ok, msg = _check_rate_limit(buyer_address)
    checks.append({"check": "rate_limit", "passed": ok, "detail": msg})
    if not ok:
        all_passed = False

    # 3. Amount limits
    ok, msg = _check_amount_limits(quantity, price_per_unit_usd, total_usd)
    checks.append({"check": "amount_limits", "passed": ok, "detail": msg})
    if not ok:
        all_passed = False

    # 4. Self-trading detection
    ok, msg = _check_self_trading(buyer_address, seller_address)
    checks.append({"check": "self_trade_detection", "passed": ok, "detail": msg})
    if not ok:
        all_passed = False

    # 5. Double-spend protection
    ok, msg = _check_double_spend(listing_id, buyer_address, quantity)
    checks.append({"check": "double_spend_protection", "passed": ok, "detail": msg})
    if not ok:
        all_passed = False

    # 6. Risk-adjusted transaction limit (high risk = lower max)
    risk_max = MAX_TRANSACTION_USD * (risk_score / 100)
    if total_usd > risk_max and risk_score < 50:
        checks.append({
            "check": "risk_adjusted_limit",
            "passed": False,
            "detail": f"Transaction ${total_usd:,.2f} exceeds risk-adjusted limit ${risk_max:,.2f} (risk score: {risk_score})"
        })
        all_passed = False
    else:
        checks.append({
            "check": "risk_adjusted_limit",
            "passed": True,
            "detail": f"Within risk-adjusted limit: ${total_usd:,.2f} <= ${risk_max:,.2f}"
        })

    passed_count = sum(1 for c in checks if c["passed"])
    failed_count = sum(1 for c in checks if not c["passed"])

    return SecurityCheck(
        passed=all_passed,
        checks_run=len(checks),
        checks_passed=passed_count,
        checks_failed=failed_count,
        details=checks,
    )


# ── Full Pipeline: One function to run the entire flow ───────────────────────

def execute_lightning_transaction(
    listing_id,
    listing_type,
    buyer_address,
    seller_address,
    asset_name,
    quantity,
    price_per_unit_usd,
    risk_score,
    inspector_decision,
):
    """
    Execute the complete Lightning transaction pipeline with security layers.

    Security stages:
    0. Inspector validation (pre-check)
    1. Security checks (wallet, rate limit, amount, self-trade, double-spend)
    2. Invoice creation
    3. Edge node RFQ
    4. Payment routing
    5. HTLC preimage verification
    6. Asset swap
    7. Certificate generation
    """
    transaction_id = f"ltx_{secrets.token_hex(12)}"
    nonce = _generate_transaction_nonce()
    start_time = time.time()
    stages = []

    # ── Stage 0: Inspector Validation ─────────────────────────────────────
    if inspector_decision != "approved":
        return TransactionResult(
            transaction_id=transaction_id,
            status="rejected",
            listing_id=listing_id,
            listing_type=listing_type,
            buyer_address=buyer_address,
            seller_address=seller_address,
            asset_name=asset_name,
            asset_quantity=quantity,
            invoice={},
            edge_quote={},
            created_at=datetime.now(timezone.utc).isoformat(),
            pipeline_stages=[{
                "stage": "inspector_validation",
                "status": "failed",
                "message": f"Inspector decision was '{inspector_decision}', not 'approved'. Transaction blocked.",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }],
        )

    stages.append({
        "stage": "inspector_validation",
        "status": "passed",
        "message": f"Listing approved by inspector (risk score: {risk_score}/100)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 1: Security Checks ──────────────────────────────────────────
    security = run_security_checks(
        buyer_address, seller_address, listing_id,
        quantity, price_per_unit_usd, risk_score
    )

    if not security.passed:
        failed_checks = [c for c in security.details if not c["passed"]]
        stages.append({
            "stage": "security_checks",
            "status": "failed",
            "message": f"Security blocked: {failed_checks[0]['detail']}",
            "data": {
                "checks_run": security.checks_run,
                "checks_passed": security.checks_passed,
                "checks_failed": security.checks_failed,
                "failed_checks": failed_checks,
                "nonce": nonce,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        return TransactionResult(
            transaction_id=transaction_id,
            status="security_blocked",
            listing_id=listing_id,
            listing_type=listing_type,
            buyer_address=buyer_address,
            seller_address=seller_address,
            asset_name=asset_name,
            asset_quantity=quantity,
            invoice={},
            edge_quote={},
            created_at=datetime.now(timezone.utc).isoformat(),
            pipeline_stages=stages,
        )

    stages.append({
        "stage": "security_checks",
        "status": "passed",
        "message": f"All {security.checks_run} security checks passed",
        "data": {
            "checks_run": security.checks_run,
            "checks_passed": security.checks_passed,
            "all_checks": security.details,
            "nonce": nonce,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 2: Create Invoice ───────────────────────────────────────────
    invoice, preimage = create_invoice(
        listing_id, asset_name, quantity, price_per_unit_usd, buyer_address
    )
    stages.append({
        "stage": "invoice_created",
        "status": "completed",
        "message": f"Lightning invoice for {invoice.amount_sats:,} sats (${invoice.amount_usd:,.2f})",
        "data": {
            "invoice_id": invoice.invoice_id,
            "amount_sats": invoice.amount_sats,
            "amount_usd": invoice.amount_usd,
            "payment_hash": invoice.payment_hash,
            "bolt11": invoice.payment_request[:40] + "...",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 3: RFQ to Edge Node ────────────────────────────────────────
    quote = request_edge_quote(asset_name, quantity, price_per_unit_usd)
    quote = accept_quote(quote)
    stages.append({
        "stage": "edge_node_rfq",
        "status": "accepted",
        "message": f"Edge node quoted {quote.spread_pct}% spread ({quote.total_sats:,} sats total)",
        "data": {
            "quote_id": quote.quote_id,
            "edge_node": quote.edge_node_id,
            "base_sats": quote.btc_price_sats,
            "spread_pct": quote.spread_pct,
            "total_sats": quote.total_sats,
            "total_usd": quote.total_usd,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 4: Route Payment ───────────────────────────────────────────
    payment = simulate_lightning_payment(invoice, preimage)
    stages.append({
        "stage": "payment_routed",
        "status": "completed",
        "message": f"Payment routed through {payment['num_hops']} hops in {payment['settlement_time_ms']}ms (fee: {payment['fee_sats']} sats)",
        "data": {
            "payment_hash": payment["payment_hash"],
            "fee_sats": payment["fee_sats"],
            "fee_usd": payment["fee_usd"],
            "hops": payment["num_hops"],
            "settlement_ms": payment["settlement_time_ms"],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 5: HTLC Preimage Verification ──────────────────────────────
    htlc_ok, htlc_msg = _verify_htlc_preimage(
        payment["payment_preimage"], payment["payment_hash"]
    )
    if not htlc_ok:
        stages.append({
            "stage": "htlc_verification",
            "status": "failed",
            "message": htlc_msg,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return TransactionResult(
            transaction_id=transaction_id,
            status="htlc_failed",
            listing_id=listing_id,
            listing_type=listing_type,
            buyer_address=buyer_address,
            seller_address=seller_address,
            asset_name=asset_name,
            asset_quantity=quantity,
            invoice={"payment_hash": payment["payment_hash"]},
            edge_quote={},
            created_at=stages[0]["timestamp"],
            pipeline_stages=stages,
        )

    stages.append({
        "stage": "htlc_verification",
        "status": "passed",
        "message": "HTLC preimage cryptographically verified — payment is authentic",
        "data": {
            "preimage_prefix": payment["payment_preimage"][:16] + "...",
            "hash_match": True,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 6: Asset Swap ──────────────────────────────────────────────
    swap = simulate_asset_swap(quote, payment)
    stages.append({
        "stage": "asset_swap",
        "status": "completed",
        "message": f"{quantity}x {asset_name} tokens transferred via Taproot Asset swap in {swap['swap_time_ms']}ms",
        "data": {
            "swap_id": swap["swap_id"],
            "taproot_tx": swap["taproot_tx_hash"][:24] + "...",
            "swap_time_ms": swap["swap_time_ms"],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 7: Certificate ─────────────────────────────────────────────
    total_usd = quantity * price_per_unit_usd
    certificate = generate_transfer_certificate(
        transaction_id, buyer_address, seller_address,
        asset_name, quantity, price_per_unit_usd, total_usd,
        payment, swap
    )

    # Add security metadata to certificate
    certificate["security"] = {
        "nonce": nonce,
        "checks_passed": security.checks_run,
        "htlc_verified": True,
        "rate_limit_remaining": RATE_LIMIT_PER_WALLET - len(_rate_limit_store.get(buyer_address, [])),
    }

    stages.append({
        "stage": "certificate_issued",
        "status": "completed",
        "message": f"Transfer certificate {certificate['certificate_id']} issued with security attestation",
        "data": {
            "certificate_id": certificate["certificate_id"],
            "certificate_hash": certificate["certificate_hash"][:24] + "...",
            "security_nonce": nonce,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    total_time_ms = int((time.time() - start_time) * 1000)

    # Log for double-spend protection
    _transaction_log[transaction_id] = {
        "key": f"{listing_id}:{buyer_address}:{quantity}",
        "status": "completed",
        "timestamp": time.time(),
    }
    # Cleanup old logs (keep last 1000)
    if len(_transaction_log) > 1000:
        oldest = sorted(_transaction_log.keys(), key=lambda k: _transaction_log[k]["timestamp"])
        for k in oldest[:500]:
            del _transaction_log[k]

    return TransactionResult(
        transaction_id=transaction_id,
        status="completed",
        listing_id=listing_id,
        listing_type=listing_type,
        buyer_address=buyer_address,
        seller_address=seller_address,
        asset_name=asset_name,
        asset_quantity=quantity,
        invoice={
            "invoice_id": invoice.invoice_id,
            "payment_hash": invoice.payment_hash,
            "amount_sats": invoice.amount_sats,
            "amount_usd": invoice.amount_usd,
            "bolt11": invoice.payment_request,
        },
        edge_quote={
            "quote_id": quote.quote_id,
            "edge_node": quote.edge_node_id,
            "spread_pct": quote.spread_pct,
            "total_sats": quote.total_sats,
        },
        payment_preimage=preimage,
        taproot_tx_hash=swap["taproot_tx_hash"],
        settlement_time_ms=payment["settlement_time_ms"] + swap["swap_time_ms"],
        certificate=certificate,
        created_at=stages[0]["timestamp"],
        completed_at=stages[-1]["timestamp"],
        pipeline_stages=stages,
    )