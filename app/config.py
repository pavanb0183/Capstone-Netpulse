import os
import secrets
from pathlib import Path

from dotenv import load_dotenv, set_key


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE)


JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET_KEY:
    JWT_SECRET_KEY = secrets.token_urlsafe(48)
    ENV_FILE.touch(mode=0o600, exist_ok=True)
    set_key(str(ENV_FILE), "JWT_SECRET_KEY", JWT_SECRET_KEY, quote_mode="never")
    os.environ["JWT_SECRET_KEY"] = JWT_SECRET_KEY
if len(JWT_SECRET_KEY) < 32:
    raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters")

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_SECONDS = 30 * 60
JWT_ISSUER = "netpulse-local"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
