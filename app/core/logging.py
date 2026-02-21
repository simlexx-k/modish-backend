"""
Logging configuration for Modish Mix Store Backend API
"""

import logging
import sys
from typing import Any, Dict
import json
from datetime import datetime
from app.core.config import settings

class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        if hasattr(record, "extra_fields"):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry)

def setup_logging() -> None:
    """Setup application logging configuration"""
    
    # Create logger
    logger = logging.getLogger("modish_mix")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    
    # Remove existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    
    # Set formatter based on environment
    if settings.ENVIRONMENT == "production":
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
    
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler for production
    if settings.ENVIRONMENT == "production":
        file_handler = logging.FileHandler("logs/app.log")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    # Set specific logger levels
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
    
    # Propagate to root logger
    logger.propagate = False

def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the given name"""
    return logging.getLogger(f"modish_mix.{name}")

def log_with_context(logger: logging.Logger, message: str, **kwargs: Any) -> None:
    """Log a message with additional context"""
    extra_fields = {
        "user_id": kwargs.get("user_id"),
        "request_id": kwargs.get("request_id"),
        "ip_address": kwargs.get("ip_address"),
        "user_agent": kwargs.get("user_agent"),
        "endpoint": kwargs.get("endpoint"),
        "method": kwargs.get("method"),
        "status_code": kwargs.get("status_code"),
        "response_time": kwargs.get("response_time"),
    }
    
    # Remove None values
    extra_fields = {k: v for k, v in extra_fields.items() if v is not None}
    
    if extra_fields:
        logger.info(message, extra={"extra_fields": extra_fields})
    else:
        logger.info(message)
