"""
Unit tests for security module
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi import HTTPException

from app.core.security import (
    RateLimiter, SecurityMiddleware, RateLimitMiddleware,
    verify_webhook_signature, sanitize_input, validate_file_upload
)

class TestRateLimiter:
    """Test RateLimiter class"""
    
    @pytest.fixture
    def rate_limiter(self):
        return RateLimiter()
    
    @pytest.mark.asyncio
    async def test_is_allowed_new_key(self, rate_limiter):
        """Test that new keys are allowed"""
        result = await rate_limiter.is_allowed("test_key", 10, 60)
        assert result is True
    
    @pytest.mark.asyncio
    async def test_is_allowed_within_limit(self, rate_limiter):
        """Test that requests within limit are allowed"""
        key = "test_key"
        limit = 5
        
        # Make 4 requests (should all be allowed)
        for i in range(4):
            result = await rate_limiter.is_allowed(key, limit, 60)
            assert result is True
        
        # 5th request should still be allowed
        result = await rate_limiter.is_allowed(key, limit, 60)
        assert result is True
    
    @pytest.mark.asyncio
    async def test_is_allowed_exceeds_limit(self, rate_limiter):
        """Test that requests exceeding limit are blocked"""
        key = "test_key"
        limit = 3
        
        # Make 3 requests (should all be allowed)
        for i in range(3):
            result = await rate_limiter.is_allowed(key, limit, 60)
            assert result is True
        
        # 4th request should be blocked
        result = await rate_limiter.is_allowed(key, limit, 60)
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_remaining(self, rate_limiter):
        """Test getting remaining requests"""
        key = "test_key"
        limit = 10
        
        # Make 3 requests
        for i in range(3):
            await rate_limiter.is_allowed(key, limit, 60)
        
        remaining, reset_time = await rate_limiter.get_remaining(key, limit, 60)
        assert remaining == 7
        assert isinstance(reset_time, int)

class TestSecurityMiddleware:
    """Test SecurityMiddleware class"""
    
    @pytest.fixture
    def middleware(self):
        return SecurityMiddleware(app=None)
    
    @pytest.mark.asyncio
    async def test_security_headers_added(self, middleware):
        """Test that security headers are added to response"""
        request = MagicMock()
        response = MagicMock()
        response.headers = {}
        
        # Mock the call_next function
        async def mock_call_next(req):
            return response
        
        # Call the middleware
        result = await middleware.dispatch(request, mock_call_next)
        
        # Check that security headers were added
        assert "X-Content-Type-Options" in result.headers
        assert "X-Frame-Options" in result.headers
        assert "X-XSS-Protection" in result.headers
        assert "Referrer-Policy" in result.headers
        assert "Permissions-Policy" in result.headers
        assert "Content-Security-Policy" in result.headers

class TestSecurityUtilities:
    """Test security utility functions"""
    
    def test_verify_webhook_signature_valid(self):
        """Test webhook signature verification with valid signature"""
        payload = b"test_payload"
        secret = "test_secret"
        
        # Generate valid signature
        import hmac
        import hashlib
        expected_signature = hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        result = verify_webhook_signature(payload, expected_signature, secret)
        assert result is True
    
    def test_verify_webhook_signature_invalid(self):
        """Test webhook signature verification with invalid signature"""
        payload = b"test_payload"
        secret = "test_secret"
        invalid_signature = "invalid_signature"
        
        result = verify_webhook_signature(payload, invalid_signature, secret)
        assert result is False
    
    def test_sanitize_input(self):
        """Test input sanitization"""
        dangerous_input = '<script>alert("xss")</script>'
        sanitized = sanitize_input(dangerous_input)
        
        # Check that dangerous characters are removed
        assert '<' not in sanitized
        assert '>' not in sanitized
        assert '"' not in sanitized
        assert "'" not in sanitized
    
    def test_validate_file_upload_valid_image(self):
        """Test file upload validation with valid image"""
        filename = "test.jpg"
        content_type = "image/jpeg"
        max_size = 1024 * 1024  # 1MB
        
        result = validate_file_upload(filename, content_type, max_size)
        assert result is True
    
    def test_validate_file_upload_invalid_extension(self):
        """Test file upload validation with invalid extension"""
        filename = "test.exe"
        content_type = "image/jpeg"
        max_size = 1024 * 1024
        
        result = validate_file_upload(filename, content_type, max_size)
        assert result is False
    
    def test_validate_file_upload_invalid_content_type(self):
        """Test file upload validation with invalid content type"""
        filename = "test.jpg"
        content_type = "application/executable"
        max_size = 1024 * 1024
        
        result = validate_file_upload(filename, content_type, max_size)
        assert result is False
