from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.auth import UserFilters


def list_users(db: Session, filters: UserFilters) -> tuple[list[User], int]:
    conditions = []
    if filters.role is not None:
        conditions.append(User.role == filters.role)
    if filters.search:
        search = filters.search.strip().lower()
        conditions.append(
            or_(
                func.lower(User.email).contains(search, autoescape=True),
                func.lower(User.full_name).contains(search, autoescape=True),
            )
        )

    total = db.execute(
        select(func.count()).select_from(User).where(*conditions)
    ).scalar_one()
    sort_column = {
        "id": User.id,
        "email": User.email,
        "full_name": User.full_name,
        "created_at": User.created_at,
    }[filters.sort_by]
    sort_expression = (
        sort_column.asc() if filters.sort_order == "asc" else sort_column.desc()
    )
    statement = (
        select(User)
        .where(*conditions)
        .order_by(sort_expression, User.id.asc())
        .offset((filters.page - 1) * filters.size)
        .limit(filters.size)
    )
    return list(db.scalars(statement).all()), total
