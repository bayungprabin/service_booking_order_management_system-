from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_role
from app.models.enums import UserRole
from app.schemas.auth import UserFilters, UserPageResponse
from app.schemas.errors import error_responses
from app.services.user import list_users

router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)


@router.get(
    "",
    response_model=UserPageResponse,
    summary="List users",
    responses=error_responses(401, 403, 422, 500),
)
def list_all(
    filters: Annotated[UserFilters, Query()],
    db: Session = Depends(get_db),
) -> UserPageResponse:
    items, total = list_users(db, filters)
    return UserPageResponse(
        items=items,
        total=total,
        page=filters.page,
        size=filters.size,
    )
