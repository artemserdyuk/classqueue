from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from classqueue.domain.errors import ConflictError, UnauthorizedError
from classqueue.schemas.errors import ErrorDetail, ErrorResponse


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
    )


async def handle_conflict(_: Request, exc: Exception) -> JSONResponse:
    return error_response(409, "CONFLICT", str(exc))


async def handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    return error_response(422, "VALIDATION_ERROR", "Request validation failed.")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ConflictError, handle_conflict)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(UnauthorizedError, handle_unauthorized)


async def handle_unauthorized(_: Request, exc: Exception) -> JSONResponse:
    response = error_response(401, "UNAUTHORIZED", str(exc))
    response.headers["WWW-Authenticate"] = "Bearer"
    return response
