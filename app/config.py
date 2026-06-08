import os

class Config:
    API_KEY = os.getenv("API_KEY", "")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///app.db")
    STRIPE_SECRET = os.getenv("STRIPE_SECRET", "")
