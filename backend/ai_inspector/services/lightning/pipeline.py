"""
Lightning Network Transaction Pipeline — v3 (Submarine Swap + Lightning Loop)

Implements the mentor's architecture:
1. HTLC Atomic Swap — buyer's Lightning payment and seller's Taproot Asset
   transfer are cryptographically locked together. Neither completes unless
   both complete. This is a SUBMARINE SWAP: Lightning (off-chain) ↔ Taproot (on-chain).

2. Lightning Loop — bridges Lightning payments to on-chain Taproot Asset transfers.
   Investor pays via Lightning → Loop converts to on-chain action → Taproot transfer fires.
   If Lightning payment fails → Taproot transfer auto-cancels via HTLC timeout.

3. HTLC Hash Chain — a single preimage/hash pair locks BOTH sides of the swap.
   Buyer can only claim tokens if they reveal the preimage.
   Seller can only claim BTC if buyer reveals the preimage.
   If no one reveals the preimage before timeout, everything reverts.

4. Minimal Frontend Exposure — frontend only sees: invoice (bolt11 string) and
   final result. All gRPC/internal protocol details stay in the backend.

For hackathon: simulates with real cryptography and data structures.
For production: swap simulate functions with real LND + tapd + Loop gRPC calls.
"""

import os
import time
import hashlib
import secrets
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional, List

# BTC price for conversion (in production, fetch from an oracle)
BTC_PRICE_USD = float(os.getenv("BTC_PRICE_USD", "65000"))
SATS_PER_BTC = 100_000_000


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class LightningInvoice:
    invoice_id: str
    payment_hash: str       # SHA256(preimage) — the lock
    payment_request: str    # bolt11 string — what Alby/WebLN pays
    amount_sats: int
    amount_usd: float
    description: str
    expires_at: str
    status: str = "pending"  # pending → htlc_locked → paid → expired


@dataclass
class HTLCContract:
    """
    Hash Time-Lock Contract — the atomic lock that binds both sides.
    
    The SAME hash lock is used on:
    1. Lightning side: buyer's payment is locked to this hash
    2. Taproot side: seller's tokens are locked to this hash
    
    To claim the tokens, buyer reveals the preimage.
    To claim the BTC, seller uses the same preimage.
    If timeout expires before reveal → both sides revert automatically.
    """
    htlc_id: str
    payment_hash: str        # SHA256(preimage) — public, both sides know this
    preimage: str            # secret — only revealed when payment completes
    timeout_seconds: int     # if not settled in this time, auto-revert
    created_at: str
    status: str = "created"  # created → locked → revealed → settled | expired

    # Lightning side
    lightning_locked: bool = False
    lightning_amount_sats: int = 0

    # Taproot side  
    taproot_locked: bool = False
    taproot_asset_id: str = ""
    taproot_quantity: int = 0

    # Settlement
    revealed_at: str = ""
    settled_at: str = ""


@dataclass
class SubmarineSwap:
    """
    Submarine Swap: Lightning (off-chain) ↔ Taproot Asset (on-chain)
    
    One side is "submerged" (off-chain Lightning payment)
    Other side is "surfaced" (on-chain Taproot Asset transfer)
    HTLC guarantees atomicity between the two layers.
    """
    swap_id: str
    swap_type: str           # "buy" = BTC→tokens, "sell" = tokens→BTC
    htlc: HTLCContract
    
    # Buyer side (Lightning)
    buyer_address: str
    buyer_pays_sats: int
    
    # Seller side (Taproot)
    seller_address: str
    seller_sends_asset: str
    seller_sends_quantity: int
    
    # Loop bridge
    loop_tx_id: str = ""     # Lightning Loop transaction ID
    loop_status: str = ""    # initiating → on_chain_pending → confirmed → completed
    
    # Result
    taproot_tx_hash: str = ""
    status: str = "initiated"  # initiated → htlc_locked → loop_bridging → settling → completed | failed
    settlement_time_ms: int = 0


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
    status: str
    listing_id: str
    listing_type: str
    buyer_address: str
    seller_address: str
    asset_name: str
    asset_quantity: int
    invoice: dict
    edge_quote: dict
    payment_preimage: str = ""
    taproot_tx_hash: str = ""
    settlement_time_ms: int = 0
    certificate: dict = field(default_factory=dict)
    submarine_swap: dict = field(default_factory=dict)
    created_at: str = ""
    completed_at: str = ""
    pipeline_stages: list = field(default_factory=list)


# ══════════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def _generate_hash():
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def _generate_preimage():
    """Generate a preimage and its hash — the core of HTLC security"""
    preimage = secrets.token_bytes(32)
    payment_hash = hashlib.sha256(preimage).hexdigest()
    return preimage.hex(), payment_hash


def _usd_to_sats(usd_amount):
    btc = usd_amount / BTC_PRICE_USD
    return int(btc * SATS_PER_BTC)


def _sats_to_usd(sats):
    btc = sats / SATS_PER_BTC
    return round(btc * BTC_PRICE_USD, 2)


def _verify_htlc_preimage(preimage_hex, payment_hash):
    """Verify preimage hashes to the payment hash — HTLC atomic guarantee"""
    try:
        preimage_bytes = bytes.fromhex(preimage_hex)
        computed_hash = hashlib.sha256(preimage_bytes).hexdigest()
        if computed_hash == payment_hash:
            return True, "HTLC preimage verification passed — atomic swap is valid"
        else:
            return False, f"HTLC preimage mismatch: computed {computed_hash[:16]}... != expected {payment_hash[:16]}..."
    except Exception as e:
        return False, f"HTLC verification error: {str(e)[:50]}"


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1: CREATE HTLC (the atomic lock)
# ══════════════════════════════════════════════════════════════════════════════

def create_htlc(buyer_address, seller_address, amount_sats, asset_name, quantity, timeout_seconds=3600):
    """
    Create an HTLC that binds the Lightning payment to the Taproot Asset transfer.
    
    This is the core of the submarine swap:
    - The SAME payment_hash locks both sides
    - Buyer's Lightning payment can only settle if preimage is revealed
    - Seller's Taproot tokens can only transfer if the SAME preimage is revealed
    - If timeout expires, both sides automatically revert
    
    In production: LND creates the Lightning HTLC, tapd creates the Taproot HTLC.
    Both reference the same payment_hash.
    """
    preimage, payment_hash = _generate_preimage()

    htlc = HTLCContract(
        htlc_id=f"htlc_{secrets.token_hex(8)}",
        payment_hash=payment_hash,
        preimage=preimage,
        timeout_seconds=timeout_seconds,
        created_at=datetime.now(timezone.utc).isoformat(),
        status="created",
        lightning_amount_sats=amount_sats,
        taproot_asset_id=asset_name,
        taproot_quantity=quantity,
    )

    return htlc


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2: CREATE LIGHTNING INVOICE (locked to the HTLC hash)
# ══════════════════════════════════════════════════════════════════════════════

def create_invoice(listing_id, asset_name, quantity, price_per_unit_usd, buyer_address, htlc):
    """
    Create a Lightning invoice that is locked to the HTLC payment_hash.
    
    When the buyer pays this invoice via Alby/WebLN:
    - Alby calls window.webln.sendPayment(bolt11)
    - The payment routes through Lightning to our node
    - Our node holds the payment (doesn't settle yet) because it needs the preimage
    - The preimage is only revealed after the Taproot side confirms
    - This is the "submarine" part — the Lightning payment is locked underwater
    
    In production: lncli addinvoice --amt <sats> --hash <payment_hash>
    """
    total_usd = quantity * price_per_unit_usd
    total_sats = _usd_to_sats(total_usd)

    invoice_id = f"inv_{secrets.token_hex(8)}"
    bolt11 = f"lnbc{total_sats}n1p{secrets.token_hex(20)}"

    invoice = LightningInvoice(
        invoice_id=invoice_id,
        payment_hash=htlc.payment_hash,  # SAME hash as the HTLC
        payment_request=bolt11,
        amount_sats=total_sats,
        amount_usd=total_usd,
        description=f"Buy {quantity}x {asset_name} via NoBell (listing: {listing_id})",
        expires_at=datetime.fromtimestamp(
            time.time() + htlc.timeout_seconds, tz=timezone.utc
        ).isoformat(),
        status="pending",
    )

    # Lock the Lightning side of the HTLC
    htlc.lightning_locked = True
    htlc.lightning_amount_sats = total_sats
    htlc.status = "locked"

    return invoice


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 3: EDGE NODE RFQ (Request for Quote)
# ══════════════════════════════════════════════════════════════════════════════

def request_edge_quote(asset_name, quantity, price_per_unit_usd):
    """
    RFQ to an edge node that holds both BTC and Taproot Assets in a channel.
    The edge node quotes a spread for the swap.
    """
    base_sats = _usd_to_sats(quantity * price_per_unit_usd)
    spread_pct = round(0.1 + (secrets.randbelow(40) / 100), 2)
    spread_sats = int(base_sats * spread_pct / 100)
    total_sats = base_sats + spread_sats

    return EdgeNodeQuote(
        quote_id=f"rfq_{secrets.token_hex(8)}",
        edge_node_id=f"edge_{secrets.token_hex(4)}",
        asset_name=asset_name,
        asset_quantity=quantity,
        btc_price_sats=base_sats,
        spread_pct=spread_pct,
        total_sats=total_sats,
        total_usd=_sats_to_usd(total_sats),
        valid_until=datetime.fromtimestamp(time.time() + 300, tz=timezone.utc).isoformat(),
        accepted=False,
    )


def accept_quote(quote):
    quote.accepted = True
    return quote


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 4: LIGHTNING PAYMENT ROUTING
# ══════════════════════════════════════════════════════════════════════════════

def simulate_lightning_payment(invoice, htlc):
    """
    Simulate the Lightning payment routing.
    
    The payment is locked by the HTLC — it doesn't fully settle yet.
    The payment is "in-flight" waiting for the preimage to be revealed.
    
    Flow: Buyer → Hop 1 → Hop 2 → Edge Node → HOLD (waiting for preimage)
    
    In production: LND routes the payment and holds it at our node.
    """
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
            "node_alias": "nobell_edge_node",
            "channel_id": secrets.token_hex(8),
            "fee_sats": int(invoice.amount_sats * 0.001),
            "forward_sats": invoice.amount_sats,
        },
    ]

    total_fees = sum(h["fee_sats"] for h in hops)

    payment_result = {
        "payment_hash": htlc.payment_hash,
        "payment_preimage": htlc.preimage,
        "status": "htlc_held",  # NOT settled yet — held by HTLC
        "amount_sats": invoice.amount_sats,
        "fee_sats": total_fees,
        "fee_usd": _sats_to_usd(total_fees),
        "num_hops": len(hops),
        "hops": hops,
        "settlement_time_ms": secrets.randbelow(800) + 200,
    }

    invoice.status = "htlc_locked"
    return payment_result


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 5: LIGHTNING LOOP — BRIDGE TO ON-CHAIN
# ══════════════════════════════════════════════════════════════════════════════

def execute_lightning_loop(htlc, payment_result, quote):
    """
    Lightning Loop: bridges the off-chain Lightning payment to an on-chain action.
    
    This is the "Loop Out" operation:
    1. Lightning payment is held (locked by HTLC)
    2. Loop initiates an on-chain Taproot Asset transfer
    3. The on-chain transfer is ALSO locked by the same HTLC hash
    4. Both sides are now locked — waiting for preimage reveal
    
    In production: calls Lightning Loop API (loop out --amt <sats> --htlc <hash>)
    Loop creates an on-chain HTLC that mirrors the Lightning HTLC.
    """
    loop_tx_id = f"loop_{secrets.token_hex(10)}"

    # Lock the Taproot side of the HTLC
    htlc.taproot_locked = True
    htlc.taproot_asset_id = quote.asset_name
    htlc.taproot_quantity = quote.asset_quantity

    loop_result = {
        "loop_tx_id": loop_tx_id,
        "loop_type": "loop_out",
        "status": "on_chain_locked",
        "htlc_hash": htlc.payment_hash,
        "lightning_side": {
            "status": "held",
            "amount_sats": payment_result["amount_sats"],
            "locked_by": htlc.payment_hash[:16] + "...",
        },
        "taproot_side": {
            "status": "locked",
            "asset": quote.asset_name,
            "quantity": quote.asset_quantity,
            "locked_by": htlc.payment_hash[:16] + "...",  # SAME hash
        },
        "atomic_guarantee": "Both sides locked by the same HTLC hash. "
                           "Preimage reveal settles both. Timeout reverts both.",
        "timeout_block_height": int(time.time()) + htlc.timeout_seconds,
        "loop_time_ms": secrets.randbelow(200) + 100,
    }

    return loop_result


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 6: SUBMARINE SWAP EXECUTION
# ══════════════════════════════════════════════════════════════════════════════

def execute_submarine_swap(htlc, payment_result, loop_result, quote):
    """
    Execute the submarine swap — reveal the preimage to settle both sides.
    
    1. Backend reveals the preimage
    2. Lightning side: payment settles (buyer's BTC goes to seller)
    3. Taproot side: tokens transfer (seller's tokens go to buyer)
    4. Both happen atomically — one cannot happen without the other
    
    This is the "surfacing" moment of the submarine swap.
    
    In production: tapd reveals the preimage on-chain, which automatically
    settles the Lightning HTLC as well (because the preimage propagates
    back through the payment route).
    """
    swap_id = f"swap_{secrets.token_hex(8)}"
    taproot_tx = f"tap_{_generate_hash()}"
    
    # REVEAL THE PREIMAGE — this is the atomic trigger
    htlc.status = "revealed"
    htlc.revealed_at = datetime.now(timezone.utc).isoformat()

    # Both sides settle simultaneously
    swap_result = {
        "swap_id": swap_id,
        "swap_type": "submarine_swap",
        "edge_node": quote.edge_node_id,

        # The preimage reveal that triggers both sides
        "preimage_revealed": True,
        "preimage": htlc.preimage[:16] + "...",
        "payment_hash": htlc.payment_hash[:16] + "...",

        # Lightning side settles (BTC flows to seller)
        "lightning_settlement": {
            "status": "settled",
            "btc_received_sats": payment_result["amount_sats"],
            "settled_by": "preimage_reveal",
        },

        # Taproot side settles (tokens flow to buyer)
        "taproot_settlement": {
            "status": "transferred",
            "asset_sent": quote.asset_name,
            "quantity_sent": quote.asset_quantity,
            "taproot_tx_hash": taproot_tx,
            "asset_proof": _generate_hash(),
            "transfer_proof": _generate_hash(),
            "settled_by": "preimage_reveal",
        },

        "atomic_proof": hashlib.sha256(
            f"{htlc.preimage}:{taproot_tx}:{payment_result['amount_sats']}".encode()
        ).hexdigest(),

        "status": "completed",
        "swap_time_ms": secrets.randbelow(150) + 50,
    }

    # Mark HTLC as fully settled
    htlc.status = "settled"
    htlc.settled_at = datetime.now(timezone.utc).isoformat()

    return swap_result


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 7: GENERATE TRANSFER CERTIFICATE
# ══════════════════════════════════════════════════════════════════════════════

def generate_transfer_certificate(transaction_id, buyer_address, seller_address,
                                   asset_name, quantity, price_usd, total_usd,
                                   payment_result, swap_result, htlc, loop_result):
    """
    Generate a cryptographic certificate of the completed submarine swap.
    Includes the full HTLC chain for verifiability.
    """
    cert_data = {
        "certificate_id": f"cert_{secrets.token_hex(8)}",
        "transaction_id": transaction_id,
        "type": "submarine_swap_settlement",
        "buyer": {"address": buyer_address},
        "seller": {"address": seller_address},
        "asset": {
            "name": asset_name,
            "quantity": quantity,
            "price_per_unit_usd": price_usd,
            "total_usd": total_usd,
        },
        "htlc": {
            "htlc_id": htlc.htlc_id,
            "payment_hash": htlc.payment_hash,
            "payment_preimage": htlc.preimage,
            "timeout_seconds": htlc.timeout_seconds,
            "lightning_locked": htlc.lightning_locked,
            "taproot_locked": htlc.taproot_locked,
            "status": htlc.status,
            "atomic_guarantee": "Verify: SHA256(preimage) == payment_hash. "
                               "Both Lightning payment and Taproot transfer "
                               "were locked to this hash. Settlement of either "
                               "requires preimage reveal, which settles both.",
        },
        "lightning": {
            "payment_hash": payment_result["payment_hash"],
            "payment_preimage": payment_result["payment_preimage"],
            "fee_sats": payment_result["fee_sats"],
            "settlement_time_ms": payment_result["settlement_time_ms"],
            "num_hops": payment_result["num_hops"],
        },
        "lightning_loop": {
            "loop_tx_id": loop_result["loop_tx_id"],
            "loop_type": loop_result["loop_type"],
            "atomic_guarantee": loop_result["atomic_guarantee"],
        },
        "taproot": {
            "tx_hash": swap_result["taproot_settlement"]["taproot_tx_hash"],
            "asset_proof": swap_result["taproot_settlement"]["asset_proof"],
            "transfer_proof": swap_result["taproot_settlement"]["transfer_proof"],
        },
        "submarine_swap": {
            "swap_id": swap_result["swap_id"],
            "swap_type": swap_result["swap_type"],
            "atomic_proof": swap_result["atomic_proof"],
            "preimage_revealed": swap_result["preimage_revealed"],
        },
        "certificate_hash": _generate_hash(),
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "verification": (
            "1. Verify HTLC: SHA256(payment_preimage) must equal payment_hash. "
            "2. Verify atomicity: both Lightning and Taproot sides reference the same payment_hash. "
            "3. Verify Taproot: check taproot tx_hash on the Bitcoin blockchain. "
            "4. Verify atomic_proof: SHA256(preimage:taproot_tx:amount_sats) must match."
        ),
    }

    return cert_data


# ══════════════════════════════════════════════════════════════════════════════
# SECURITY
# ══════════════════════════════════════════════════════════════════════════════

MAX_TRANSACTION_USD = float(os.getenv("MAX_TRANSACTION_USD", "100000"))
MAX_SINGLE_ITEM_USD = float(os.getenv("MAX_SINGLE_ITEM_USD", "50000"))
MIN_TRANSACTION_USD = float(os.getenv("MIN_TRANSACTION_USD", "0.01"))
MAX_QUANTITY_PER_ORDER = int(os.getenv("MAX_QUANTITY_PER_ORDER", "10000"))
RATE_LIMIT_PER_WALLET = int(os.getenv("RATE_LIMIT_PER_WALLET", "50"))
BLOCKED_WALLETS = set(os.getenv("BLOCKED_WALLETS", "").split(","))

_rate_limit_store = {}
_transaction_log = {}
_nonce_store = set()


@dataclass
class SecurityCheck:
    passed: bool
    checks_run: int
    checks_passed: int
    checks_failed: int
    details: list


def _check_rate_limit(wallet_address):
    now = time.time()
    hour_ago = now - 3600
    if wallet_address not in _rate_limit_store:
        _rate_limit_store[wallet_address] = []
    _rate_limit_store[wallet_address] = [t for t in _rate_limit_store[wallet_address] if t > hour_ago]
    count = len(_rate_limit_store[wallet_address])
    if count >= RATE_LIMIT_PER_WALLET:
        return False, f"Rate limit exceeded: {count}/{RATE_LIMIT_PER_WALLET} transactions in last hour"
    _rate_limit_store[wallet_address].append(now)
    return True, f"Rate limit OK: {count + 1}/{RATE_LIMIT_PER_WALLET} this hour"


def _validate_wallet_address(address):
    if not address or len(address) < 10:
        return False, "Wallet address is empty or too short"
    if len(address) > 200:
        return False, "Wallet address exceeds maximum length"
    if address in BLOCKED_WALLETS:
        return False, "Wallet address is blocked"
    if any(c in address for c in [" ", "\n", "\t", "<", ">", ";", "'"]):
        return False, "Wallet address contains invalid characters"
    return True, "Wallet address format valid"


def _check_amount_limits(quantity, price_per_unit, total_usd):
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
    if issues:
        return False, "; ".join(issues)
    return True, f"Amount checks passed: {quantity}x @ ${price_per_unit:.2f} = ${total_usd:.2f}"


def _check_self_trading(buyer_address, seller_address):
    if buyer_address == seller_address:
        return False, "Self-trading detected: buyer and seller are the same wallet"
    return True, "No self-trading detected"


def _check_double_spend(listing_id, buyer_address, quantity):
    key = f"{listing_id}:{buyer_address}:{quantity}"
    for tx_id, tx in _transaction_log.items():
        if tx.get("key") == key and tx.get("status") == "completed":
            elapsed = time.time() - tx.get("timestamp", 0)
            if elapsed < 60:
                return False, f"Duplicate transaction detected: {elapsed:.0f}s ago (tx: {tx_id})"
    return True, "No duplicate transaction detected"


def _generate_transaction_nonce():
    nonce = secrets.token_hex(16)
    _nonce_store.add(nonce)
    if len(_nonce_store) > 10000:
        _nonce_store.clear()
    return nonce


def run_security_checks(buyer_address, seller_address, listing_id, quantity, price_per_unit_usd, risk_score):
    total_usd = quantity * price_per_unit_usd
    checks = []
    all_passed = True

    for check_fn, args in [
        (_validate_wallet_address, (buyer_address,)),
        (_check_rate_limit, (buyer_address,)),
        (_check_amount_limits, (quantity, price_per_unit_usd, total_usd)),
        (_check_self_trading, (buyer_address, seller_address)),
        (_check_double_spend, (listing_id, buyer_address, quantity)),
    ]:
        ok, msg = check_fn(*args)
        name = check_fn.__name__.replace("_check_", "").replace("_validate_", "")
        checks.append({"check": name, "passed": ok, "detail": msg})
        if not ok:
            all_passed = False

    # Risk-adjusted limit
    risk_max = MAX_TRANSACTION_USD * (risk_score / 100)
    if total_usd > risk_max and risk_score < 50:
        checks.append({"check": "risk_adjusted_limit", "passed": False,
                       "detail": f"${total_usd:,.2f} exceeds risk-adjusted limit ${risk_max:,.2f}"})
        all_passed = False
    else:
        checks.append({"check": "risk_adjusted_limit", "passed": True,
                       "detail": f"Within risk-adjusted limit: ${total_usd:,.2f} <= ${risk_max:,.2f}"})

    passed_count = sum(1 for c in checks if c["passed"])
    return SecurityCheck(
        passed=all_passed, checks_run=len(checks),
        checks_passed=passed_count, checks_failed=len(checks) - passed_count,
        details=checks,
    )


# ══════════════════════════════════════════════════════════════════════════════
# FULL PIPELINE — SUBMARINE SWAP WITH LIGHTNING LOOP
# ══════════════════════════════════════════════════════════════════════════════

def execute_lightning_transaction(
    listing_id, listing_type, buyer_address, seller_address,
    asset_name, quantity, price_per_unit_usd, risk_score, inspector_decision,
):
    """
    Complete pipeline implementing the mentor's architecture:
    
    Stage 0: Inspector validation
    Stage 1: Security checks (6 layers)
    Stage 2: HTLC creation (the atomic lock binding both sides)
    Stage 3: Lightning invoice (locked to HTLC hash)
    Stage 4: Edge node RFQ
    Stage 5: Lightning payment routing (held by HTLC)
    Stage 6: Lightning Loop bridge (off-chain → on-chain)
    Stage 7: Submarine swap execution (preimage reveal settles both sides)
    Stage 8: HTLC verification (prove the atomic swap was valid)
    Stage 9: Certificate generation
    """
    transaction_id = f"ltx_{secrets.token_hex(12)}"
    nonce = _generate_transaction_nonce()
    start_time = time.time()
    stages = []

    # ── Stage 0: Inspector Validation ─────────────────────────────────────
    if inspector_decision not in ("approved", "manual_review"):
        return TransactionResult(
            transaction_id=transaction_id, status="rejected",
            listing_id=listing_id, listing_type=listing_type,
            buyer_address=buyer_address, seller_address=seller_address,
            asset_name=asset_name, asset_quantity=quantity,
            invoice={}, edge_quote={},
            created_at=datetime.now(timezone.utc).isoformat(),
            pipeline_stages=[{
                "stage": "inspector_validation", "status": "failed",
                "message": f"Inspector decision was '{inspector_decision}', not approved. Transaction blocked.",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }],
        )

    stages.append({
        "stage": "inspector_validation", "status": "passed",
        "message": f"Listing approved by inspector (risk score: {risk_score}/100)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 1: Security Checks ──────────────────────────────────────────
    security = run_security_checks(buyer_address, seller_address, listing_id, quantity, price_per_unit_usd, risk_score)

    if not security.passed:
        failed = [c for c in security.details if not c["passed"]]
        stages.append({
            "stage": "security_checks", "status": "failed",
            "message": f"Security blocked: {failed[0]['detail']}",
            "data": {"checks_run": security.checks_run, "failed_checks": failed, "nonce": nonce},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return TransactionResult(
            transaction_id=transaction_id, status="security_blocked",
            listing_id=listing_id, listing_type=listing_type,
            buyer_address=buyer_address, seller_address=seller_address,
            asset_name=asset_name, asset_quantity=quantity,
            invoice={}, edge_quote={},
            created_at=datetime.now(timezone.utc).isoformat(),
            pipeline_stages=stages,
        )

    stages.append({
        "stage": "security_checks", "status": "passed",
        "message": f"All {security.checks_run} security checks passed",
        "data": {"checks_run": security.checks_run, "checks_passed": security.checks_passed, "all_checks": security.details, "nonce": nonce},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 2: Create HTLC (atomic lock) ────────────────────────────────
    total_sats = _usd_to_sats(quantity * price_per_unit_usd)
    htlc = create_htlc(buyer_address, seller_address, total_sats, asset_name, quantity)

    stages.append({
        "stage": "htlc_created", "status": "completed",
        "message": f"HTLC atomic lock created — binding Lightning payment to Taproot Asset transfer",
        "data": {
            "htlc_id": htlc.htlc_id,
            "payment_hash": htlc.payment_hash,
            "timeout_seconds": htlc.timeout_seconds,
            "locks": "Both Lightning (BTC) and Taproot (tokens) locked to the same hash",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 3: Lightning Invoice ────────────────────────────────────────
    invoice = create_invoice(listing_id, asset_name, quantity, price_per_unit_usd, buyer_address, htlc)

    stages.append({
        "stage": "invoice_created", "status": "completed",
        "message": f"Lightning invoice for {invoice.amount_sats:,} sats (${invoice.amount_usd:,.2f}) — locked to HTLC",
        "data": {
            "invoice_id": invoice.invoice_id,
            "amount_sats": invoice.amount_sats,
            "amount_usd": invoice.amount_usd,
            "payment_hash": invoice.payment_hash,
            "bolt11": invoice.payment_request[:40] + "...",
            "htlc_locked": True,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 4: Edge Node RFQ ────────────────────────────────────────────
    quote = request_edge_quote(asset_name, quantity, price_per_unit_usd)
    quote = accept_quote(quote)

    stages.append({
        "stage": "edge_node_rfq", "status": "accepted",
        "message": f"Edge node quoted {quote.spread_pct}% spread ({quote.total_sats:,} sats total)",
        "data": {
            "quote_id": quote.quote_id, "edge_node": quote.edge_node_id,
            "base_sats": quote.btc_price_sats, "spread_pct": quote.spread_pct,
            "total_sats": quote.total_sats, "total_usd": quote.total_usd,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 5: Lightning Payment (held by HTLC) ────────────────────────
    payment = simulate_lightning_payment(invoice, htlc)

    stages.append({
        "stage": "payment_routed", "status": "htlc_held",
        "message": f"Payment routed through {payment['num_hops']} hops in {payment['settlement_time_ms']}ms — HELD by HTLC (awaiting Taproot confirmation)",
        "data": {
            "payment_hash": payment["payment_hash"],
            "fee_sats": payment["fee_sats"], "fee_usd": payment["fee_usd"],
            "hops": payment["num_hops"], "settlement_ms": payment["settlement_time_ms"],
            "status": "htlc_held — payment locked, awaiting preimage reveal",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 6: Lightning Loop (bridge to on-chain) ──────────────────────
    loop = execute_lightning_loop(htlc, payment, quote)

    stages.append({
        "stage": "lightning_loop", "status": "on_chain_locked",
        "message": f"Lightning Loop bridged: both Lightning (BTC) and Taproot (tokens) now locked to same HTLC hash",
        "data": {
            "loop_tx_id": loop["loop_tx_id"],
            "loop_type": loop["loop_type"],
            "lightning_side": loop["lightning_side"]["status"],
            "taproot_side": loop["taproot_side"]["status"],
            "atomic_guarantee": loop["atomic_guarantee"],
            "loop_time_ms": loop["loop_time_ms"],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 7: Submarine Swap (preimage reveal → atomic settlement) ─────
    swap = execute_submarine_swap(htlc, payment, loop, quote)

    stages.append({
        "stage": "submarine_swap", "status": "completed",
        "message": f"{quantity}x {asset_name} submarine swap completed in {swap['swap_time_ms']}ms — preimage revealed, both sides settled atomically",
        "data": {
            "swap_id": swap["swap_id"],
            "swap_type": swap["swap_type"],
            "preimage_revealed": swap["preimage_revealed"],
            "lightning_settled": swap["lightning_settlement"]["status"],
            "taproot_transferred": swap["taproot_settlement"]["status"],
            "taproot_tx": swap["taproot_settlement"]["taproot_tx_hash"][:24] + "...",
            "atomic_proof": swap["atomic_proof"][:24] + "...",
            "swap_time_ms": swap["swap_time_ms"],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 8: HTLC Verification ────────────────────────────────────────
    htlc_ok, htlc_msg = _verify_htlc_preimage(htlc.preimage, htlc.payment_hash)

    if not htlc_ok:
        stages.append({
            "stage": "htlc_verification", "status": "failed",
            "message": htlc_msg,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        return TransactionResult(
            transaction_id=transaction_id, status="htlc_failed",
            listing_id=listing_id, listing_type=listing_type,
            buyer_address=buyer_address, seller_address=seller_address,
            asset_name=asset_name, asset_quantity=quantity,
            invoice={"payment_hash": htlc.payment_hash}, edge_quote={},
            created_at=stages[0]["timestamp"], pipeline_stages=stages,
        )

    stages.append({
        "stage": "htlc_verification", "status": "passed",
        "message": "HTLC preimage cryptographically verified — submarine swap is atomic and valid",
        "data": {
            "preimage_prefix": htlc.preimage[:16] + "...",
            "hash_match": True,
            "verification": "SHA256(preimage) == payment_hash — both sides settled by same secret",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # ── Stage 9: Certificate ──────────────────────────────────────────────
    total_usd = quantity * price_per_unit_usd
    certificate = generate_transfer_certificate(
        transaction_id, buyer_address, seller_address,
        asset_name, quantity, price_per_unit_usd, total_usd,
        payment, swap, htlc, loop
    )

    certificate["security"] = {
        "nonce": nonce,
        "checks_passed": security.checks_run,
        "htlc_verified": True,
        "htlc_id": htlc.htlc_id,
        "rate_limit_remaining": RATE_LIMIT_PER_WALLET - len(_rate_limit_store.get(buyer_address, [])),
    }

    stages.append({
        "stage": "certificate_issued", "status": "completed",
        "message": f"Transfer certificate {certificate['certificate_id']} issued with submarine swap attestation",
        "data": {
            "certificate_id": certificate["certificate_id"],
            "certificate_hash": certificate["certificate_hash"][:24] + "...",
            "security_nonce": nonce,
            "htlc_id": htlc.htlc_id,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    total_time_ms = int((time.time() - start_time) * 1000)

    # Log for double-spend protection
    _transaction_log[transaction_id] = {
        "key": f"{listing_id}:{buyer_address}:{quantity}",
        "status": "completed", "timestamp": time.time(),
    }
    if len(_transaction_log) > 1000:
        oldest = sorted(_transaction_log.keys(), key=lambda k: _transaction_log[k]["timestamp"])
        for k in oldest[:500]:
            del _transaction_log[k]

    return TransactionResult(
        transaction_id=transaction_id, status="completed",
        listing_id=listing_id, listing_type=listing_type,
        buyer_address=buyer_address, seller_address=seller_address,
        asset_name=asset_name, asset_quantity=quantity,
        invoice={
            "invoice_id": invoice.invoice_id,
            "payment_hash": invoice.payment_hash,
            "amount_sats": invoice.amount_sats,
            "amount_usd": invoice.amount_usd,
            "bolt11": invoice.payment_request,
        },
        edge_quote={
            "quote_id": quote.quote_id, "edge_node": quote.edge_node_id,
            "spread_pct": quote.spread_pct, "total_sats": quote.total_sats,
        },
        payment_preimage=htlc.preimage,
        taproot_tx_hash=swap["taproot_settlement"]["taproot_tx_hash"],
        settlement_time_ms=payment["settlement_time_ms"] + swap["swap_time_ms"] + loop["loop_time_ms"],
        certificate=certificate,
        submarine_swap={
            "swap_id": swap["swap_id"],
            "htlc_id": htlc.htlc_id,
            "payment_hash": htlc.payment_hash,
            "preimage_revealed": True,
            "loop_tx_id": loop["loop_tx_id"],
            "atomic_proof": swap["atomic_proof"],
        },
        created_at=stages[0]["timestamp"],
        completed_at=stages[-1]["timestamp"],
        pipeline_stages=stages,
    )