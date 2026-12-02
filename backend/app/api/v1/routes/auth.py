from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    Header,
    HTTPException,
    Response,
    status,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.schemas.errors import error_responses
from app.services.auth import (
    authenticate_user,
    create_user,
    issue_refresh_token,
    revoke_refresh_token_family,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])
REFRESH_COOKIE_NAME = "refresh_token"


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a customer account",
    responses=error_responses(409, 422, 500),
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> User:
    return create_user(
        db,
        email=str(payload.email),
        full_name=payload.full_name,
        password=payload.password,
        role=UserRole.CUSTOMER,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in with JSON credentials",
    responses=error_responses(401, 422, 500),
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = authenticate_user(
        db, email=str(payload.email), password=payload.password
    )
    return _issue_token_response(user, db, response)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Exchange OAuth2 password credentials for a token",
    responses=error_responses(401, 422, 500),
)
def issue_oauth_token(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    try:
        user = authenticate_user(
            db, email=form_data.username, password=form_data.password
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    return _issue_token_response(user, db, response)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate the refresh token and issue an access token",
    responses=error_responses(401, 403, 500),
)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    origin: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> TokenResponse:
    _validate_cookie_request_origin(origin, get_settings())
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    replacement, user_id = rotate_refresh_token(db, refresh_token)
    _set_refresh_cookie(response, replacement, get_settings())
    return TokenResponse(access_token=create_access_token(user_id))


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Revoke the refresh token family",
    responses=error_responses(403, 500),
)
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    origin: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    _validate_cookie_request_origin(origin, settings)
    revoke_refresh_token_family(db, refresh_token)
    _clear_refresh_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the authenticated user",
    responses=error_responses(401, 500),
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> User:
    return current_user


def _issue_token_response(
    user: User, db: Session, response: Response
) -> TokenResponse:
    refresh_token = issue_refresh_token(db, user_id=user.id)
    _set_refresh_cookie(response, refresh_token, get_settings())
    return TokenResponse(access_token=create_access_token(user.id))


def _set_refresh_cookie(
    response: Response, refresh_token: str, settings: Settings
) -> None:
    secure = settings.environment.lower() == "production"
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/auth",
        httponly=True,
        secure=secure,
        samesite="none" if secure else "lax",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    secure = settings.environment.lower() == "production"
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/auth",
        httponly=True,
        secure=secure,
        samesite="none" if secure else "lax",
    )


def _validate_cookie_request_origin(
    origin: str | None, settings: Settings
) -> None:
    if origin is not None and origin not in settings.cors_allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )
