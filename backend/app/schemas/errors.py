from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    detail: str | list[dict[str, Any]]
    code: str


_ERROR_DESCRIPTIONS = {
    401: "Authentication is required or credentials are invalid.",
    403: "The authenticated user does not have permission.",
    404: "The requested resource was not found.",
    409: "The request conflicts with the current resource state.",
    422: "The request failed validation.",
    500: "An unexpected server error occurred.",
}


def error_responses(*status_codes: int) -> dict[int, dict[str, Any]]:
    return {
        status_code: {
            "model": ErrorResponse,
            "description": _ERROR_DESCRIPTIONS[status_code],
        }
        for status_code in status_codes
    }
