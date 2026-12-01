from typing import Annotated, cast

from fastapi import Depends, Request

from classqueue.bootstrap import Container
from classqueue.services.auth import AuthService


async def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


async def get_auth_service(
    container: Annotated[Container, Depends(get_container)],
) -> AuthService:
    return container.auth
