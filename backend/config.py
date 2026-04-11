from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    MONGODB_URL: str
    MONGODB_DB: str = "NoBell"

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    DEMO_MODE_ENABLED: bool = False

    SEPOLIA_RPC_URL: str = ""
    SERVICER_PRIVATE_KEY: str = ""
    SHARE_TOKEN_ADDRESS: str = ""
    MARKETPLACE_ADDRESS: str = ""
    CERTIFICATE_ANCHOR_ADDRESS: str = ""

    PINATA_JWT: str = ""
    LNBITS_URL: str = ""
    LNBITS_INVOICE_KEY: str = ""
    LNBITS_WEBHOOK_SECRET: str = ""
    PUBLIC_BACKEND_URL: str = ""
    CORS_ORIGINS: str = "*"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
