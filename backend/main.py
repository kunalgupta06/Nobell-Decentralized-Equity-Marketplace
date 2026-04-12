from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db import init_db
from routers.auth import router as auth_router
from routers.users import router as users_router
from routers.companies import router as companies_router
from routers.listings import router as listings_router
from routers.cart import router as cart_router
from routers.checkout import router as checkout_router
from routers.inspector import router as inspector_router
from routers.portfolio import router as portfolio_router
from routers.verify import router as verify_router
from routers.webhooks import router as webhooks_router
from integration import router as integration_router
from wallet_router import router as wallet_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="NoBell API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(companies_router)
app.include_router(listings_router)
app.include_router(cart_router)
app.include_router(checkout_router)
app.include_router(inspector_router)
app.include_router(portfolio_router)
app.include_router(verify_router)
app.include_router(webhooks_router)
app.include_router(integration_router)
app.include_router(wallet_router)



@app.get("/health")
async def health():
    return {"status": "ok"}