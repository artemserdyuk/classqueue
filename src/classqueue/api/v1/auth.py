from typing import Annotated

from fastapi import APIRouter, Depends, status

from classqueue.api.dependencies import get_auth_service
from classqueue.schemas.auth import RegisterRequest, UserResponse
from classqueue.schemas.errors import ErrorResponse
from classqueue.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserResponse,
    responses={
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def register_user(
    body: RegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    user = await service.register(
        email=body.email,
        password=body.password.get_secret_value(),
    )
    return UserResponse.model_validate(user)
