from typing import Annotated

from fastapi import APIRouter, Depends

from classqueue.api.dependencies import get_current_user
from classqueue.domain.entities import User
from classqueue.schemas.auth import UserResponse
from classqueue.schemas.errors import ErrorResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me",
    response_model=UserResponse,
    responses={401: {"model": ErrorResponse}},
)
async def read_me(
    user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(user)
