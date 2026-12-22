from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.errors import AppError, app_error_handler, error_payload
from app.infrastructure.db.connection import database


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if not database.is_connected:
        await database.connect()
    yield
    if database.is_connected:
        await database.disconnect()


def create_app() -> FastAPI:
    application = FastAPI(
        title="NusantaraPay Routing Engine",
        version="0.1.0",
        description=(
            "Synthetic correspondent-network administration API. "
            "This service does not execute real payments."
        ),
        lifespan=lifespan,
    )
    application.add_exception_handler(AppError, app_error_handler)

    @application.exception_handler(RequestValidationError)
    async def validation_handler(_, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_payload(
                "VALIDATION_ERROR",
                "Request validation failed",
                {"errors": exc.errors()},
            ),
        )

    application.include_router(api_router)
    return application


app = create_app()
