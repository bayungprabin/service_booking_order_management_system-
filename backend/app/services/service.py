import logging
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.service import Service
from app.schemas.service import (
    ServiceCreateRequest,
    ServiceFilters,
    ServiceUpdateRequest,
)

logger = logging.getLogger(__name__)


def create_service(db: Session, payload: ServiceCreateRequest) -> Service:
    service = Service(
        name=payload.name,
        description=payload.description,
        price=payload.price,
        duration_minutes=payload.duration_minutes,
        is_active=payload.is_active,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    logger.info("Created service %s", service.id)
    return service


def get_public_service(db: Session, service_id: int) -> Service:
    service = db.scalar(
        select(Service).where(Service.id == service_id, Service.is_active.is_(True))
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )
    return service


def get_admin_service(db: Session, service_id: int) -> Service:
    service = db.scalar(select(Service).where(Service.id == service_id))
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )
    return service


def list_public_services(
    db: Session, filters: ServiceFilters
) -> tuple[list[Service], int]:
    statement = select(Service).where(Service.is_active.is_(True))

    if filters.search:
        statement = statement.where(
            func.lower(Service.name).contains(
                filters.search.strip().lower(), autoescape=True
            )
        )
    if filters.min_price is not None:
        statement = statement.where(Service.price >= filters.min_price)
    if filters.max_price is not None:
        statement = statement.where(Service.price <= filters.max_price)

    count_statement = statement.with_only_columns(func.count()).order_by(None)
    total = db.execute(count_statement).scalar_one()

    sort_column = {
        "id": Service.id,
        "name": Service.name,
        "price": Service.price,
        "duration_minutes": Service.duration_minutes,
        "created_at": Service.created_at,
    }[filters.sort_by]
    sort_expression = (
        sort_column.asc() if filters.sort_order == "asc" else sort_column.desc()
    )

    statement = statement.order_by(sort_expression, Service.id.asc())
    statement = statement.offset((filters.page - 1) * filters.size).limit(filters.size)
    return list(db.scalars(statement).all()), total


def update_service(
    db: Session, service_id: int, payload: ServiceUpdateRequest
) -> Service:
    service = get_admin_service(db, service_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    db.commit()
    db.refresh(service)
    logger.info("Updated service %s", service.id)
    return service


def update_service_price(db: Session, service_id: int, price: Decimal) -> Service:
    service = get_admin_service(db, service_id)
    service.price = price
    db.commit()
    db.refresh(service)
    logger.info("Updated price for service %s", service.id)
    return service


def update_service_availability(
    db: Session, service_id: int, is_active: bool
) -> Service:
    service = get_admin_service(db, service_id)
    service.is_active = is_active
    db.commit()
    db.refresh(service)
    logger.info(
        "Set service %s availability to %s", service.id, service.is_active
    )
    return service


def soft_delete_service(db: Session, service_id: int) -> None:
    service = get_admin_service(db, service_id)
    service.is_active = False
    db.commit()
    logger.info("Soft-deleted service %s", service.id)
