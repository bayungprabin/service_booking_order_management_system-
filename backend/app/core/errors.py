class DomainError(Exception):
    def __init__(self, detail: str, *, code: str = "conflict") -> None:
        super().__init__(detail)
        self.detail = detail
        self.code = code


class BookingTransitionError(DomainError):
    """Raised when a booking status change is not allowed."""
