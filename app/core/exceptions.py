# app/core/exceptions.py
from typing import Optional


class AppException(Exception):
    """Base application exception."""
    
    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: Optional[str] = None
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or "INTERNAL_ERROR"
        super().__init__(self.message)


class NotFoundError(AppException):
    """Resource not found exception."""
    
    def __init__(self, message: str = "Resource not found"):
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND"
        )


class ValidationError(AppException):
    """Validation error exception."""
    
    def __init__(self, message: str = "Validation error"):
        super().__init__(
            message=message,
            status_code=400,
            error_code="VALIDATION_ERROR"
        )


class AuthenticationError(AppException):
    """Authentication error exception."""
    
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            message=message,
            status_code=401,
            error_code="AUTHENTICATION_ERROR"
        )


class AuthorizationError(AppException):
    """Authorization error exception."""
    
    def __init__(self, message: str = "Access denied"):
        super().__init__(
            message=message,
            status_code=403,
            error_code="AUTHORIZATION_ERROR"
        )


class ConflictError(AppException):
    """Resource conflict exception."""
    
    def __init__(self, message: str = "Resource conflict"):
        super().__init__(
            message=message,
            status_code=409,
            error_code="CONFLICT_ERROR"
        )


class InsufficientInventoryError(AppException):
    """Insufficient inventory exception."""
    
    def __init__(self, message: str = "Insufficient inventory"):
        super().__init__(
            message=message,
            status_code=400,
            error_code="INSUFFICIENT_INVENTORY"
        )


class PaymentError(AppException):
    """Payment processing exception."""
    
    def __init__(self, message: str = "Payment failed"):
        super().__init__(
            message=message,
            status_code=402,
            error_code="PAYMENT_ERROR"
        )
