from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from classqueue.api.dependencies import get_auth_service
from classqueue.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)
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


@router.post(
    "/login",
    response_model=TokenPairResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def login_user(
    body: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPairResponse:
    pair = await service.login(
        email=body.email,
        password=body.password.get_secret_value(),
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenPairResponse.model_validate(pair)


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def refresh_tokens(
    body: RefreshRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPairResponse:
    pair = await service.refresh(body.refresh_token.get_secret_value())
    response.headers["Cache-Control"] = "no-store"
    return TokenPairResponse.model_validate(pair)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={422: {"model": ErrorResponse}},
)
async def logout_user(
    body: RefreshRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    await service.logout(body.refresh_token.get_secret_value())
    return Response(status_code=status.HTTP_204_NO_CONTENT)
