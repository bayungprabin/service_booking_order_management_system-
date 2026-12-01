from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_role
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User
from app.schemas.service import (
    AvailabilityUpdateRequest,
    PriceUpdateRequest,
    ServiceCreateRequest,
    ServiceFilters,
    ServicePageResponse,
    ServiceResponse,
    ServiceUpdateRequest,
)
from app.schemas.errors import error_responses
from app.services.service import (
    create_service,
    get_public_service,
    list_public_services,
    soft_delete_service,
    update_service,
    update_service_availability,
    update_service_price,
)

router = APIRouter(prefix="/services", tags=["services"])


@router.get(
    "",
    response_model=ServicePageResponse,
    summary="Browse active services",
    responses=error_responses(422, 500),
)
def list_services(
    filters: Annotated[ServiceFilters, Query()],
    db: Session = Depends(get_db),
) -> ServicePageResponse:
    items, total = list_public_services(db, filters)
    return ServicePageResponse(
        items=items, total=total, page=filters.page, size=filters.size
    )


@router.get(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Get an active service",
    responses=error_responses(404, 500),
)
def read_service(service_id: int, db: Session = Depends(get_db)) -> Service:
    return get_public_service(db, service_id)


@router.post(
    "",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a service",
    responses=error_responses(401, 403, 422, 500),
)
def create(
    payload: ServiceCreateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> Service:
    return create_service(db, payload)


@router.patch(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Update a service",
    responses=error_responses(401, 403, 404, 422, 500),
)
def update(
    service_id: int,
    payload: ServiceUpdateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> Service:
    return update_service(db, service_id, payload)


@router.patch(
    "/{service_id}/price",
    response_model=ServiceResponse,
    summary="Update a service price",
    responses=error_responses(401, 403, 404, 422, 500),
)
def update_price(
    service_id: int,
    payload: PriceUpdateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> Service:
    return update_service_price(db, service_id, payload.price)


@router.patch(
    "/{service_id}/availability",
    response_model=ServiceResponse,
    summary="Change service availability",
    responses=error_responses(401, 403, 404, 422, 500),
)
def update_availability(
    service_id: int,
    payload: AvailabilityUpdateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> Service:
    return update_service_availability(db, service_id, payload.is_active)


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete a service",
    responses=error_responses(401, 403, 404, 500),
)
def delete(
    service_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> None:
    soft_delete_service(db, service_id)
