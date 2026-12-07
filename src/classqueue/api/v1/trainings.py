from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, status

from classqueue.api.dependencies import (
    get_booking_service,
    get_current_user,
    get_training_service,
)
from classqueue.domain.entities import User
from classqueue.schemas.bookings import BookingResponse
from classqueue.schemas.errors import ErrorResponse
from classqueue.schemas.trainings import CreateTrainingRequest, TrainingResponse
from classqueue.services.bookings import BookingService
from classqueue.services.trainings import TrainingService

router = APIRouter(
    prefix="/training-sessions",
    tags=["training sessions"],
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)

CurrentUser = Annotated[User, Depends(get_current_user)]
TrainingDep = Annotated[TrainingService, Depends(get_training_service)]
BookingDep = Annotated[BookingService, Depends(get_booking_service)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_training(
    body: CreateTrainingRequest,
    user: CurrentUser,
    service: TrainingDep,
) -> TrainingResponse:
    training = await service.create(
        creator_id=user.id,
        title=body.title,
        starts_at=body.starts_at,
        capacity=body.capacity,
    )
    return TrainingResponse.model_validate(training)


@router.get("")
async def list_trainings(
    user: CurrentUser,
    service: TrainingDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> list[TrainingResponse]:
    trainings = await service.list_upcoming(limit=limit, offset=offset)
    return [TrainingResponse.model_validate(item) for item in trainings]


@router.post(
    "/{session_id}/bookings",
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def book_training(
    session_id: UUID,
    user: CurrentUser,
    service: BookingDep,
) -> BookingResponse:
    booking = await service.book(session_id=session_id, user_id=user.id)
    return BookingResponse.model_validate(booking)


@router.delete(
    "/{session_id}/bookings/{booking_id}",
    response_model=BookingResponse,
    responses={404: {"model": ErrorResponse}},
)
async def cancel_booking(
    session_id: UUID,
    booking_id: Annotated[int, Path(ge=-(2**31), le=2**31 - 1)],
    user: CurrentUser,
    service: BookingDep,
) -> BookingResponse:
    booking = await service.cancel(
        session_id=session_id,
        booking_id=booking_id,
        user_id=user.id,
    )
    return BookingResponse.model_validate(booking)
