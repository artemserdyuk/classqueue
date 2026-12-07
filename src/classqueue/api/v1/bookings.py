from typing import Annotated

from fastapi import APIRouter, Depends, Query

from classqueue.api.dependencies import get_booking_service, get_current_user
from classqueue.domain.entities import User
from classqueue.schemas.bookings import BookingResponse
from classqueue.schemas.errors import ErrorResponse
from classqueue.services.bookings import BookingService

router = APIRouter(
    prefix="/bookings",
    tags=["bookings"],
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)


@router.get("/me")
async def list_my_bookings(
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[BookingService, Depends(get_booking_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> list[BookingResponse]:
    bookings = await service.list_mine(user_id=user.id, limit=limit, offset=offset)
    return [BookingResponse.model_validate(item) for item in bookings]
