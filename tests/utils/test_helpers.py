"""
Test helper utilities for common testing operations
"""

import json
import random
import string
from typing import Dict, Any, List
from datetime import datetime, timedelta
from decimal import Decimal

def generate_random_string(length: int = 10) -> str:
    """Generate a random string for testing."""
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

def generate_random_email() -> str:
    """Generate a random email for testing."""
    username = generate_random_string(8)
    domain = generate_random_string(6)
    return f"{username}@{domain}.com"

def generate_random_phone() -> str:
    """Generate a random Kenyan phone number for testing."""
    prefix = random.choice(['+2547', '+2541', '+2542', '+2543', '+2544', '+2545', '+2546', '+2548', '+2549'])
    number = ''.join(random.choices(string.digits, k=8))
    return f"{prefix}{number}"

def generate_random_sku() -> str:
    """Generate a random SKU for testing."""
    prefix = random.choice(['MM', 'TEST', 'PROD'])
    category = random.choice(['TEE', 'SHOES', 'BAG', 'HAT'])
    number = ''.join(random.choices(string.digits, k=3))
    return f"{prefix}-{category}-{number}"

def generate_random_price(min_price: float = 100.0, max_price: float = 10000.0) -> Decimal:
    """Generate a random price for testing."""
    return Decimal(str(random.uniform(min_price, max_price))).quantize(Decimal('0.01'))

def create_test_user_data(**overrides) -> Dict[str, Any]:
    """Create test user data with optional overrides."""
    base_data = {
        "email": generate_random_email(),
        "password": "testpassword123",
        "first_name": "Test",
        "last_name": "User",
        "phone": generate_random_phone(),
        "role": "customer"
    }
    base_data.update(overrides)
    return base_data

def create_test_product_data(**overrides) -> Dict[str, Any]:
    """Create test product data with optional overrides."""
    base_data = {
        "sku": generate_random_sku(),
        "name": f"Test Product {generate_random_string(5)}",
        "slug": f"test-product-{generate_random_string(5)}",
        "description": f"A test product for testing - {generate_random_string(20)}",
        "price": generate_random_price(),
        "currency": "KES",
        "category_id": 1,
        "brand": "Test Brand",
        "is_active": True
    }
    base_data.update(overrides)
    return base_data

def create_test_order_data(**overrides) -> Dict[str, Any]:
    """Create test order data with optional overrides."""
    base_data = {
        "delivery_method": "local_pickup",
        "currency": "KES",
        "notes": f"Test order notes - {generate_random_string(10)}"
    }
    base_data.update(overrides)
    return base_data

def create_test_payment_data(**overrides) -> Dict[str, Any]:
    """Create test payment data with optional overrides."""
    base_data = {
        "order_id": 1,
        "amount": generate_random_price(),
        "currency": "KES",
        "provider": "mpesa",
        "phone_number": generate_random_phone(),
        "reference": f"TEST-{generate_random_string(8)}"
    }
    base_data.update(overrides)
    return base_data

def create_test_review_data(**overrides) -> Dict[str, Any]:
    """Create test review data with optional overrides."""
    base_data = {
        "rating": random.randint(1, 5),
        "title": f"Test Review {generate_random_string(5)}",
        "comment": f"This is a test review comment - {generate_random_string(20)}",
        "product_id": 1
    }
    base_data.update(overrides)
    return base_data

def create_test_coupon_data(**overrides) -> Dict[str, Any]:
    """Create test coupon data with optional overrides."""
    base_data = {
        "code": f"TEST{generate_random_string(6).upper()}",
        "name": f"Test Coupon {generate_random_string(5)}",
        "description": f"Test coupon description - {generate_random_string(20)}",
        "discount_type": "percentage",
        "discount_value": "10",
        "valid_from": datetime.now().isoformat(),
        "valid_until": (datetime.now() + timedelta(days=30)).isoformat(),
        "usage_limit": 100,
        "per_user_limit": 1
    }
    base_data.update(overrides)
    return base_data

def assert_response_structure(response_data: Dict[str, Any], expected_fields: List[str]):
    """Assert that response data contains expected fields."""
    for field in expected_fields:
        assert field in response_data, f"Field '{field}' not found in response"

def assert_error_response(response_data: Dict[str, Any], expected_status: int = 400):
    """Assert that response is an error response."""
    assert "error" in response_data or "detail" in response_data, "Response should contain error information"

def create_test_variant_data(**overrides) -> Dict[str, Any]:
    """Create test variant data with optional overrides."""
    base_data = {
        "name": f"Test Variant {generate_random_string(5)}",
        "variant_data": {
            "color": random.choice(["Red", "Blue", "Green", "Black", "White"]),
            "size": random.choice(["S", "M", "L", "XL", "XXL"])
        },
        "price_adjustment": "0.00",
        "stock_quantity": random.randint(0, 100),
        "is_active": True
    }
    base_data.update(overrides)
    return base_data

def create_test_media_data(**overrides) -> Dict[str, Any]:
    """Create test media data with optional overrides."""
    base_data = {
        "media_type": "image",
        "alt_text": f"Test image alt text - {generate_random_string(10)}",
        "caption": f"Test image caption - {generate_random_string(15)}",
        "is_primary": False,
        "tags": ["test", "sample", "demo"]
    }
    base_data.update(overrides)
    return base_data
