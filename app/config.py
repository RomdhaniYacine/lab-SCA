import os

class Config:
    API_KEY = "AKIAIOSFODNN7EXAMPLE"                      # clé fictive AWS
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///app.db")
    STRIPE_SECRET = "sk_live_REDACTED_FOR_LAB"   # clé fictive Stripe
