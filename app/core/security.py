"""
Security and authentication utilities for Modish Mix Store Backend API
"""

from fastapi import Request, Response, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response as StarletteResponse
import time
import hashlib
import hmac
import json
import logging
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, deque
import asyncio
from datetime import datetime, timedelta

from app.core.config import settings
import bcrypt

logger = logging.getLogger(__name__)

def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

# Security token scheme
security = HTTPBearer(auto_error=False)

# Rate limiting storage (in production, use Redis)
class RateLimiter:
    """In-memory rate limiter (use Redis in production)"""
    
    def __init__(self):
        self.requests: Dict[str, deque] = defaultdict(deque)
        self.lock = asyncio.Lock()
    
    async def is_allowed(self, key: str, limit: int, window: int) -> bool:
        """Check if request is allowed within rate limit"""
        async with self.lock:
            now = time.time()
            window_start = now - window
            
            # Clean old requests
            while self.requests[key] and self.requests[key][0] < window_start:
                self.requests[key].popleft()
            
            # Check if limit exceeded
            if len(self.requests[key]) >= limit:
                return False
            
            # Add current request
            self.requests[key].append(now)
            return True
    
    async def get_remaining(self, key: str, limit: int, window: int) -> Tuple[int, int]:
        """Get remaining requests and reset time"""
        async with self.lock:
            now = time.time()
            window_start = now - window
            
            # Clean old requests
            while self.requests[key] and self.requests[key][0] < window_start:
                self.requests[key].popleft()
            
            remaining = max(0, limit - len(self.requests[key]))
            reset_time = int(window_start + window)
            
            return remaining, reset_time

# Global rate limiter instance
rate_limiter = RateLimiter()

class SecurityMiddleware(BaseHTTPMiddleware):
    """Security middleware for adding security headers and basic protection"""
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Add security headers
        response = await call_next(request)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        # Content Security Policy
        # In development, allow API + local dev ports for XHR/WebSocket
        connect_src = "'self'"
        try:
            from app.core.config import settings as _settings
            # Build connect-src from allowed origins to reduce CSP friction in dev
            origins = _settings.ALLOWED_ORIGINS if isinstance(_settings.ALLOWED_ORIGINS, list) else []
            extra = [o for o in origins if o.startswith('http://localhost') or o.startswith('http://127.0.0.1')]
            if extra:
                connect_src = " ".join([connect_src, *extra])
            # Fallback: allow any localhost port in development
            if _settings.ENVIRONMENT != 'production':
                # Ensure common dev ports are included
                extra_hosts = {"http://localhost:5173", "http://localhost:5180", "http://127.0.0.1:3001"}
                current = set(connect_src.split())
                connect_src = " ".join(current.union(extra_hosts))
        except Exception:
            pass

        csp_policy = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://fastapi.tiangolo.com; "
            "worker-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "img-src 'self' data: https:; "
            "font-src 'self' https://fonts.gstatic.com; "
            f"connect-src {connect_src}; "
            "frame-ancestors 'none';"
        )
        response.headers["Content-Security-Policy"] = csp_policy
        
        # HSTS (only in production)
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        return response

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware"""
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Get client identifier (IP address or user ID)
        client_id = self._get_client_id(request)
        
        # Check rate limits
        per_minute_allowed = await rate_limiter.is_allowed(
            f"{client_id}:minute", 
            settings.RATE_LIMIT_PER_MINUTE, 
            60
        )
        
        per_hour_allowed = await rate_limiter.is_allowed(
            f"{client_id}:hour", 
            settings.RATE_LIMIT_PER_HOUR, 
            3600
        )
        
        if not per_minute_allowed or not per_hour_allowed:
            # Get remaining requests info
            remaining_min, reset_min = await rate_limiter.get_remaining(
                f"{client_id}:minute", 
                settings.RATE_LIMIT_PER_MINUTE, 
                60
            )
            remaining_hour, reset_hour = await rate_limiter.get_remaining(
                f"{client_id}:hour", 
                settings.RATE_LIMIT_PER_HOUR, 
                3600
            )
            
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "Rate limit exceeded",
                    "message": "Too many requests",
                    "limits": {
                        "per_minute": {
                            "remaining": remaining_min,
                            "reset_time": reset_min
                        },
                        "per_hour": {
                            "remaining": remaining_hour,
                            "reset_time": reset_hour
                        }
                    }
                }
            )
        
        # Add rate limit headers
        response = await call_next(request)
        remaining_min, reset_min = await rate_limiter.get_remaining(
            f"{client_id}:minute", 
            settings.RATE_LIMIT_PER_MINUTE, 
            60
        )
        remaining_hour, reset_hour = await rate_limiter.get_remaining(
            f"{client_id}:hour", 
            settings.RATE_LIMIT_PER_HOUR, 
            3600
        )
        
        response.headers["X-RateLimit-Limit-Minute"] = str(settings.RATE_LIMIT_PER_MINUTE)
        response.headers["X-RateLimit-Remaining-Minute"] = str(remaining_min)
        response.headers["X-RateLimit-Reset-Minute"] = str(reset_min)
        response.headers["X-RateLimit-Limit-Hour"] = str(settings.RATE_LIMIT_PER_HOUR)
        response.headers["X-RateLimit-Remaining-Hour"] = str(remaining_hour)
        response.headers["X-RateLimit-Reset-Hour"] = str(reset_hour)
        
        return response
    
    def _get_client_id(self, request: Request) -> str:
        """Get client identifier for rate limiting"""
        # Try to get user ID from token first
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            try:
                # In production, decode JWT to get user ID
                # For now, use a hash of the token
                token = auth_header.split(" ")[1]
                return f"user_{hashlib.sha256(token.encode()).hexdigest()[:16]}"
            except:
                pass
        
        # Fallback to IP address
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        return request.client.host if request.client else "unknown"

def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify webhook signature for security"""
    expected_signature = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature, expected_signature)

def sanitize_input(data: str) -> str:
    """Basic input sanitization"""
    # Remove potentially dangerous characters
    dangerous_chars = ['<', '>', '"', "'", '&', ';', '(', ')', '{', '}', '[', ']']
    for char in dangerous_chars:
        data = data.replace(char, '')
    return data

def validate_file_upload(filename: str, content_type: str, max_size: int) -> bool:
    """Validate file upload for security"""
    # Check file extension
    allowed_extensions = {
        'image': ['.jpg', '.jpeg', '.png', '.gif', '.webp'],
        'document': ['.pdf', '.doc', '.docx', '.txt'],
        'video': ['.mp4', '.avi', '.mov', '.wmv']
    }
    
    # Check content type
    if content_type.startswith('image/'):
        allowed_exts = allowed_extensions['image']
    elif content_type.startswith('application/'):
        allowed_exts = allowed_extensions['document']
    elif content_type.startswith('video/'):
        allowed_exts = allowed_extensions['video']
    else:
        return False
    
    # Check file extension
    file_ext = filename.lower()
    if not any(file_ext.endswith(ext) for ext in allowed_exts):
        return False
    
    return True

# Authentication utilities
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Get current authenticated user"""
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # In production, decode JWT token here
    # For now, return a placeholder
    return {"user_id": "placeholder", "token": credentials.credentials}

async def get_current_admin_user(current_user: dict = Depends(get_current_user)):
    """Get current admin user"""
    # In production, check user role from database
    # For now, return placeholder
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )
    return current_user
