"""Custom HTTP-mapped exceptions for clean API error handling."""


class ApiError(Exception):
    """Base API error carrying an HTTP status code and safe client message."""

    status_code = 400

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class ValidationError(ApiError):
    """Raised when request input fails server-side validation."""

    status_code = 400


class AuthenticationError(ApiError):
    """Raised when credentials or authentication tokens are invalid/expired."""

    status_code = 401


class ForbiddenError(ApiError):
    """Raised when an authenticated user lacks role or ownership permission."""

    status_code = 403


class NotFoundError(ApiError):
    """Raised when a requested resource does not exist."""

    status_code = 404
