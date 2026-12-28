from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.responses import error

# ── Domain exceptions ────────────────────────────────────────

class NutriLensError(Exception):
    """Base application exception."""
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, details: dict | None = None):
        self.message = message
        self.details = details
        super().__init__(message)


class NotFoundError(NutriLensError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class ValidationError(NutriLensError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "VALIDATION_ERROR"


class AuthRequiredError(NutriLensError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "AUTH_REQUIRED"


class AuthInvalidError(NutriLensError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "AUTH_INVALID"


class ForbiddenError(NutriLensError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "FORBIDDEN"


class BarcodeInvalidError(NutriLensError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "BARCODE_INVALID"


class ProductNotFoundError(NotFoundError):
    code = "PRODUCT_NOT_FOUND"


class OcrFailedError(NutriLensError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "OCR_FAILED"


class OcrEngineUnavailableError(NutriLensError):
    """Tesseract OCR engine is not installed or not executable."""
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "OCR_ENGINE_UNAVAILABLE"


class OcrImageDownloadError(NutriLensError):
    """Failed to download image from storage."""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "OCR_IMAGE_DOWNLOAD_ERROR"


class OcrInvalidImageError(NutriLensError):
    """Image is invalid, corrupted, or unsupported format."""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "OCR_INVALID_IMAGE"


class OcrNoReadableTextError(NutriLensError):
    """OCR engine ran but produced no readable text."""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "OCR_NO_READABLE_TEXT"


class InsufficientDataError(NutriLensError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "INSUFFICIENT_DATA"


class RateLimitedError(NutriLensError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "RATE_LIMITED"


# ── Exception handlers ───────────────────────────────────────

def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(NutriLensError)
    async def nutrilens_error_handler(request: Request, exc: NutriLensError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error(code=exc.code, message=exc.message, details=exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = {"errors": exc.errors()}
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error(
                code="VALIDATION_ERROR",
                message="Request validation failed.",
                details=details,
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        # Never expose internal details to the client
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error(code="INTERNAL_ERROR", message="An unexpected error occurred."),
        )
