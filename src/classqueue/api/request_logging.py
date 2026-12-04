from time import perf_counter
from uuid import uuid4

import structlog
from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = structlog.stdlib.get_logger(__name__)


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        # Skip lifespan and other types of ASGI events.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Create a unique ID for each HTTP request.
        correlation_id = str(uuid4())

        tokens = structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
        )

        started_at = perf_counter()
        status_code = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                headers = MutableHeaders(scope=message)
                headers["X-Correlation-ID"] = correlation_id

            await send(message)

        try:
            await self.app(scope, receive, send_with_id)

        except Exception as exc:
            logger.error(
                "http_request_failed",
                error_type=type(exc).__name__,
            )
            raise

        finally:
            try:
                # Nested FastAPI routers can store the prefix on the effective route.
                effective = scope.get("fastapi", {}).get("effective_route_context")
                route = getattr(effective or scope.get("route"), "path", None)

                duration_ms = round(
                    (perf_counter() - started_at) * 1000,
                    2,
                )

                logger.info(
                    "http_request_completed",
                    method=scope["method"],
                    route=route,
                    status_code=status_code,
                    duration_ms=duration_ms,
                )

            finally:
                structlog.contextvars.reset_contextvars(**tokens)


class ClassQueueAPI(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        """Keep request context active during exception handling."""

        return RequestLoggingMiddleware(super().build_middleware_stack())
