from datetime import UTC, datetime, timedelta
import secrets

import bcrypt
import jwt

from app.core.config import get_settings


def validate_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes when UTF-8 encoded.")
    return password


def hash_password(password: str) -> str:
    validate_password(password)
    return bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt()
    ).decode("ascii")


def verify_password(password: str, hashed_password: str) -> bool:
    validate_password(password)
    return bcrypt.checkpw(
        password.encode("utf-8"), hashed_password.encode("ascii")
    )


def create_access_token(user_id: int) -> str:
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    return jwt.encode(
        {"sub": str(user_id), "exp": expires_at, "jti": secrets.token_urlsafe(16)},
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(token: str) -> int:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=["HS256"],
    )
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdecimal():
        raise jwt.InvalidTokenError("Token subject must be a user ID.")
    return int(subject)
