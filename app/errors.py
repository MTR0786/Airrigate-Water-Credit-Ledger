
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


class APIError(Exception):
    def __init__(self, status_code: int, error: str, message: str):
        self.status_code = status_code
        self.error = error
        self.message = message


async def api_error_handler(request: Request, exc: APIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error,
            "message": exc.message
        }
    )



async def validation_error_handler(request, exc: RequestValidationError):
    errors = exc.errors()

    if any("quantity" in error.get("loc", ()) for error in errors):
        return JSONResponse(
            status_code=422,
            content={
                "error": "invalid_quantity",
                "message": "Quantity must be a whole number between 1 and 1000000"
            }
        )

    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "Request validation failed"
        }
    )
