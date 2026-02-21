"""
Error handling and custom exceptions for Modish Mix Store Backend API
"""

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
import traceback
from typing import Dict, Any, Optional, Union
from datetime import datetime

logger = logging.getLogger(__name__)

# Custom error codes
class ErrorCodes:
    """Standard error codes for the application"""
    
    # Authentication & Authorization (1000-1999)
    AUTHENTICATION_FAILED = 1000
    INVALID_TOKEN = 1001
    TOKEN_EXPIRED = 1002
    INSUFFICIENT_PERMISSIONS = 1003
    ACCOUNT_LOCKED = 1004
    INVALID_CREDENTIALS = 1005
    
    # Validation Errors (2000-2999)
    VALIDATION_ERROR = 2000
    INVALID_INPUT = 2001
    MISSING_REQUIRED_FIELD = 2002
    INVALID_FORMAT = 2003
    FILE_TOO_LARGE = 2004
    INVALID_FILE_TYPE = 2005
    
    # Business Logic Errors (3000-3999)
    PRODUCT_NOT_FOUND = 3000
    INSUFFICIENT_STOCK = 3001
    ORDER_NOT_FOUND = 3002
    PAYMENT_FAILED = 3003
    COUPON_EXPIRED = 3004
    INVALID_COUPON = 3005
    
    # System Errors (4000-4999)
    INTERNAL_SERVER_ERROR = 4000
    DATABASE_ERROR = 4001
    EXTERNAL_SERVICE_ERROR = 4002
    RATE_LIMIT_EXCEEDED = 4003
    SERVICE_UNAVAILABLE = 4004
    
    # KRA Integration Errors (5000-5999)
    KRA_SERVICE_ERROR = 5000
    KRA_AUTHENTICATION_FAILED = 5001
    KRA_INVALID_RESPONSE = 5002
    KRA_TIMEOUT = 5003

# Custom exceptions
class ModishMixException(Exception):
    """Base exception for Modish Mix Store"""
    
    def __init__(
        self,
        message: str,
        error_code: int = ErrorCodes.INTERNAL_SERVER_ERROR,
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

class AuthenticationError(ModishMixException):
    """Authentication related errors"""
    
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code=ErrorCodes.AUTHENTICATION_FAILED,
            status_code=401,
            details=details
        )

class AuthorizationError(ModishMixException):
    """Authorization related errors"""
    
    def __init__(self, message: str = "Insufficient permissions", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code=ErrorCodes.INSUFFICIENT_PERMISSIONS,
            status_code=403,
            details=details
        )

class ValidationError(ModishMixException):
    """Validation related errors"""
    
    def __init__(self, message: str = "Validation error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code=ErrorCodes.VALIDATION_ERROR,
            status_code=422,
            details=details
        )

class BusinessLogicError(ModishMixException):
    """Business logic related errors"""
    
    def __init__(self, message: str, error_code: int = ErrorCodes.VALIDATION_ERROR, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=400,
            details=details
        )

class ExternalServiceError(ModishMixException):
    """External service related errors"""
    
    def __init__(self, message: str = "External service error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code=ErrorCodes.EXTERNAL_SERVICE_ERROR,
            status_code=502,
            details=details
        )

# Error response models
class ErrorResponse:
    """Standardized error response format"""
    
    def __init__(
        self,
        error_code: int,
        message: str,
        status_code: int,
        details: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None,
        request_id: Optional[str] = None
    ):
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.timestamp = timestamp or datetime.utcnow()
        self.request_id = request_id
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON response"""
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "status_code": self.status_code,
                "details": self.details,
                "timestamp": self.timestamp.isoformat(),
                "request_id": self.request_id
            }
        }

# Error handlers
async def modish_mix_exception_handler(request: Request, exc: ModishMixException) -> JSONResponse:
    """Handle custom Modish Mix exceptions"""
    logger.error(f"ModishMixException: {exc.message}", extra={
        "error_code": exc.error_code,
        "status_code": exc.status_code,
        "details": exc.details,
        "path": request.url.path,
        "method": request.method
    })
    
    error_response = ErrorResponse(
        error_code=exc.error_code,
        message=exc.message,
        status_code=exc.status_code,
        details=exc.details,
        request_id=request.headers.get("X-Request-ID")
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.to_dict()
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle validation errors"""
    logger.warning(f"Validation error: {exc.errors()}", extra={
        "path": request.url.path,
        "method": request.method
    })
    
    # Extract validation details
    validation_details = []
    for error in exc.errors():
        validation_details.append({
            "field": " -> ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    error_response = ErrorResponse(
        error_code=ErrorCodes.VALIDATION_ERROR,
        message="Validation error",
        status_code=422,
        details={"validation_errors": validation_details},
        request_id=request.headers.get("X-Request-ID")
    )
    
    return JSONResponse(
        status_code=422,
        content=error_response.to_dict()
    )

async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Handle HTTP exceptions"""
    logger.warning(f"HTTPException: {exc.detail}", extra={
        "status_code": exc.status_code,
        "path": request.url.path,
        "method": request.method
    })
    
    # Map common HTTP status codes to error codes
    status_to_error_code = {
        400: ErrorCodes.VALIDATION_ERROR,
        401: ErrorCodes.AUTHENTICATION_FAILED,
        403: ErrorCodes.INSUFFICIENT_PERMISSIONS,
        404: ErrorCodes.PRODUCT_NOT_FOUND,
        429: ErrorCodes.RATE_LIMIT_EXCEEDED,
        500: ErrorCodes.INTERNAL_SERVER_ERROR,
        502: ErrorCodes.EXTERNAL_SERVICE_ERROR,
        503: ErrorCodes.SERVICE_UNAVAILABLE
    }
    
    error_code = status_to_error_code.get(exc.status_code, ErrorCodes.INTERNAL_SERVER_ERROR)
    
    error_response = ErrorResponse(
        error_code=error_code,
        message=str(exc.detail),
        status_code=exc.status_code,
        request_id=request.headers.get("X-Request-ID")
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.to_dict()
    )

async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {str(exc)}", extra={
        "exception_type": type(exc).__name__,
        "traceback": traceback.format_exc(),
        "path": request.url.path,
        "method": request.method
    })
    
    error_response = ErrorResponse(
        error_code=ErrorCodes.INTERNAL_SERVER_ERROR,
        message="Internal server error",
        status_code=500,
        details={"exception_type": type(exc).__name__},
        request_id=request.headers.get("X-Request-ID")
    )
    
    return JSONResponse(
        status_code=500,
        content=error_response.to_dict()
    )

# Utility functions for error handling
def create_error_response(
    error_code: int,
    message: str,
    status_code: int = 500,
    details: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create a standardized error response"""
    return ErrorResponse(
        error_code=error_code,
        message=message,
        status_code=status_code,
        details=details
    ).to_dict()

def log_error(
    error: Exception,
    context: Optional[Dict[str, Any]] = None,
    level: str = "error"
) -> None:
    """Log error with context"""
    log_data = {
        "error_type": type(error).__name__,
        "error_message": str(error),
        "traceback": traceback.format_exc()
    }
    
    if context:
        log_data.update(context)
    
    if level == "error":
        logger.error("Application error occurred", extra=log_data)
    elif level == "warning":
        logger.warning("Application warning occurred", extra=log_data)
    elif level == "info":
        logger.info("Application info", extra=log_data)

# Business logic error helpers
def raise_product_not_found(product_id: str) -> None:
    """Raise product not found error"""
    raise BusinessLogicError(
        message=f"Product with ID {product_id} not found",
        error_code=ErrorCodes.PRODUCT_NOT_FOUND
    )

def raise_insufficient_stock(product_id: str, requested: int, available: int) -> None:
    """Raise insufficient stock error"""
    raise BusinessLogicError(
        message=f"Insufficient stock for product {product_id}",
        error_code=ErrorCodes.INSUFFICIENT_STOCK,
        details={
            "product_id": product_id,
            "requested": requested,
            "available": available
        }
    )

def raise_payment_failed(reason: str, transaction_id: Optional[str] = None) -> None:
    """Raise payment failed error"""
    details = {"reason": reason}
    if transaction_id:
        details["transaction_id"] = transaction_id
    
    raise BusinessLogicError(
        message="Payment processing failed",
        error_code=ErrorCodes.PAYMENT_FAILED,
        details=details
    )
