import os
import secrets

from dotenv import load_dotenv

load_dotenv()

_configured_jwt_secret = os.getenv("JWT_SECRET_KEY")
if _configured_jwt_secret and (
    len(_configured_jwt_secret) < 32 or _configured_jwt_secret.startswith("replace_")
):
    raise ValueError(
        "JWT_SECRET_KEY must be a generated secret of at least 32 characters"
    )

JWT_SECRET_KEY = _configured_jwt_secret or secrets.token_urlsafe(48)
JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "30"))
CORS_ORIGINS = tuple(
    origin.strip()
    for origin in os.getenv(
        "NETPULSE_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
)

if JWT_ACCESS_TOKEN_MINUTES < 1:
    raise ValueError("JWT_ACCESS_TOKEN_MINUTES must be at least 1")
