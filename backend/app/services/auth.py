import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.refresh_token import RefreshToken
from app.models.enums import UserRole
from app.models.user import User


def create_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: UserRole = UserRole.CUSTOMER,
) -> User:
    normalized_email = email.strip().lower()
    if db.scalar(select(User.id).where(User.email == normalized_email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=full_name.strip(),
        hashed_password=hash_password(password),
        role=role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    db.refresh(user)
    return user


def authenticate_user(db: Session, *, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if (
        user is None
        or not user.is_active
        or not verify_password(password, user.hashed_password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def issue_refresh_token(db: Session, *, user_id: int) -> str:
    refresh_token = secrets.token_urlsafe(48)
    now = datetime.now(UTC)
    token = RefreshToken(
        token_hash=hashlib.sha256(refresh_token.encode("utf-8")).hexdigest(),
        user_id=user_id,
        family_id=uuid4(),
        expires_at=now + timedelta(days=get_settings().refresh_token_expire_days),
    )
    db.add(token)
    db.commit()
    return refresh_token


def rotate_refresh_token(db: Session, refresh_token: str) -> tuple[str, int]:
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    token = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    )
    if token is None:
        raise _invalid_refresh_token()

    now = datetime.now(UTC)
    if token.revoked_at is not None:
        _revoke_family(db, token.family_id, now)
        db.commit()
        raise _invalid_refresh_token()

    expires_at = token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        token.revoked_at = now
        db.commit()
        raise _invalid_refresh_token()

    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        _revoke_family(db, token.family_id, now)
        db.commit()
        raise _invalid_refresh_token()

    token.revoked_at = now
    replacement = secrets.token_urlsafe(48)
    db.add(
        RefreshToken(
            token_hash=hashlib.sha256(replacement.encode("utf-8")).hexdigest(),
            user_id=token.user_id,
            family_id=token.family_id,
            expires_at=now + timedelta(days=get_settings().refresh_token_expire_days),
        )
    )
    db.commit()
    return replacement, user.id


def revoke_refresh_token_family(db: Session, refresh_token: str | None) -> None:
    if not refresh_token:
        return

    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    token = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    )
    if token is None:
        return

    _revoke_family(db, token.family_id, datetime.now(UTC))
    db.commit()


def _revoke_family(db: Session, family_id: UUID, revoked_at: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id)
        .values(revoked_at=func.coalesce(RefreshToken.revoked_at, revoked_at))
    )


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token.",
        headers={"WWW-Authenticate": "Bearer"},
    )
