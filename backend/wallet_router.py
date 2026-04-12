"""
Wallet Router
Endpoints for wallet management — deposit, withdraw, balance, purchase, history.

Add to backend/main.py:
    from routers.wallet import router as wallet_router
    app.include_router(wallet_router)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from wallet_service import (
    get_wallet,
    deposit,
    withdraw,
    pay_for_purchase,
    get_transaction_history,
    get_all_wallets,
)

router = APIRouter(prefix="/wallet", tags=["Wallet"])


class DepositRequest(BaseModel):
    wallet_address: str
    amount_usd: float
    method: str = "demo_deposit"
    note: Optional[str] = None


class WithdrawRequest(BaseModel):
    wallet_address: str
    amount_usd: float
    note: Optional[str] = None


class PurchaseRequest(BaseModel):
    buyer_wallet: str
    seller_wallet: str
    amount_usd: float
    asset_name: str
    quantity: int
    transaction_id: Optional[str] = None


@router.get("/{wallet_address}")
async def wallet_balance(wallet_address: str):
    """Get wallet balance and stats"""
    return await get_wallet(wallet_address)


@router.post("/deposit")
async def deposit_funds(req: DepositRequest):
    """
    Add USD to wallet.
    Demo: instant. Production: bank transfer / crypto on-ramp.
    """
    result = await deposit(req.wallet_address, req.amount_usd, req.method, req.note)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/withdraw")
async def withdraw_funds(req: WithdrawRequest):
    """Withdraw USD from wallet"""
    result = await withdraw(req.wallet_address, req.amount_usd, req.note)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/purchase")
async def process_purchase(req: PurchaseRequest):
    """
    Deduct from buyer, credit to seller.
    Called during checkout after Lightning settlement.
    """
    result = await pay_for_purchase(
        req.buyer_wallet, req.seller_wallet,
        req.amount_usd, req.asset_name, req.quantity, req.transaction_id
    )
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.get("/{wallet_address}/history")
async def transaction_history(wallet_address: str, limit: int = 50):
    """Get wallet transaction history"""
    txs = await get_transaction_history(wallet_address, limit)
    wallet = await get_wallet(wallet_address)
    return {
        "wallet_address": wallet_address,
        "balance_usd": wallet["balance_usd"],
        "transactions": txs,
        "count": len(txs),
    }


@router.get("/all/balances")
async def all_wallets():
    """Admin: see all wallet balances"""
    wallets = await get_all_wallets()
    return {"wallets": wallets, "count": len(wallets)}