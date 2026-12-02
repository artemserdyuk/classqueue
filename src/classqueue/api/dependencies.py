from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from classqueue.bootstrap import Container
from classqueue.domain.entities import User
from classqueue.domain.errors import UnauthorizedError
from classqueue.services.auth import AuthService
from classqueue.services.bookings import BookingService
from classqueue.services.trainings import TrainingService


async def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


async def get_auth_service(
    container: Annotated[Container, Depends(get_container)],
) -> AuthService:
    return container.auth


bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Authentication required.")

    return await service.get_current_user(credentials.credentials)


async def get_training_service(
    container: Annotated[Container, Depends(get_container)],
) -> TrainingService:
    return container.trainings


async def get_booking_service(
    container: Annotated[Container, Depends(get_container)],
) -> BookingService:
    return container.bookings
