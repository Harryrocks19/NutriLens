import uuid
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _req_id() -> str:
    return str(uuid.uuid4())


class SuccessResponse(BaseModel, Generic[T]):
    data: T
    request_id: str = Field(default_factory=_req_id)
    timestamp: str = Field(default_factory=_now)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
    request_id: str = Field(default_factory=_req_id)
    timestamp: str = Field(default_factory=_now)


def success(data: Any, request_id: str | None = None) -> dict:
    resp = SuccessResponse(data=data)
    if request_id:
        resp.request_id = request_id
    return resp.model_dump()


def error(code: str, message: str, details: dict | None = None, request_id: str | None = None) -> dict:
    resp = ErrorResponse(error=ErrorDetail(code=code, message=message, details=details))
    if request_id:
        resp.request_id = request_id
    return resp.model_dump()
