import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app import config

password_hash = PasswordHash.recommended()
_DUMMY_PASSWORD_HASH = password_hash.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded_hash: str | None) -> bool:
    candidate_hash = encoded_hash or _DUMMY_PASSWORD_HASH
    try:
        valid = password_hash.verify(password, candidate_hash)
    except PwdlibError:
        valid = False
    return valid and encoded_hash is not None


def create_access_token(username: str) -> str:
    issued_at = datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=config.JWT_ACCESS_TOKEN_MINUTES)
    return jwt.encode(
        {"sub": username, "iat": issued_at, "exp": expires_at},
        config.JWT_SECRET_KEY,
        algorithm=config.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(
            token,
            config.JWT_SECRET_KEY,
            algorithms=[config.JWT_ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    username = payload.get("sub")
    return username if isinstance(username, str) and username else None
