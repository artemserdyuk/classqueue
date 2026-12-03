import asyncio

import structlog
from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from classqueue.schemas.health import (
    LivenessResponse,
    ReadinessResponse,
)

router = APIRouter(
    prefix="/health",
    tags=["health"],
)

logger = structlog.stdlib.get_logger(__name__)


@router.get(
    "/live",
    response_model=LivenessResponse,
)
async def get_liveness() -> LivenessResponse:
    return LivenessResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
)
async def get_readiness(
    request: Request,
    response: Response,
) -> ReadinessResponse:
    engine: AsyncEngine = request.app.state.database.engine

    try:
        async with asyncio.timeout(2):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))

    except (TimeoutError, OSError, SQLAlchemyError) as exc:
        logger.warning(
            "database_probe_failed",
            error_type=type(exc).__name__,
        )

        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

        return ReadinessResponse(status="unavailable")

    return ReadinessResponse(status="ok")
