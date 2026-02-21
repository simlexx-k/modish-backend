"""
Pytest configuration and fixtures for Modish Mix Store Backend tests
"""

import pytest
import asyncio
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.core.config import settings
from app.db.database import get_db

# Test database URL
TEST_DATABASE_URL = "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db"

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
async def db_session():
    """Create a test database session."""
    # Create test engine
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    # Create test session
    TestingSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with TestingSessionLocal() as session:
        yield session
    
    await engine.dispose()

@pytest.fixture
def client(db_session) -> Generator:
    """Create a test client for the FastAPI app."""
    def override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()

@pytest.fixture
def mock_redis():
    """Mock Redis client for testing."""
    mock = AsyncMock()
    mock.get.return_value = None
    mock.set.return_value = True
    mock.delete.return_value = 1
    mock.exists.return_value = 0
    return mock

@pytest.fixture
def mock_elasticsearch():
    """Mock Elasticsearch client for testing."""
    mock = AsyncMock()
    mock.search.return_value = {"hits": {"total": {"value": 0}, "hits": []}}
    mock.index.return_value = {"_id": "test_id", "result": "created"}
    return mock

@pytest.fixture
def mock_minio():
    """Mock MinIO client for testing."""
    mock = AsyncMock()
    mock.put_object.return_value = {"etag": "test_etag"}
    mock.get_object.return_value = b"test_data"
    return mock

@pytest.fixture
def mock_mpesa():
    """Mock M-Pesa API for testing."""
    mock = AsyncMock()
    mock.stk_push.return_value = {
        "CheckoutRequestID": "test_request_id",
        "MerchantRequestID": "test_merchant_id",
        "ResponseCode": "0",
        "ResponseDescription": "Success"
    }
    return mock

@pytest.fixture
def mock_stripe():
    """Mock Stripe API for testing."""
    mock = AsyncMock()
    mock.PaymentIntent.create.return_value = MagicMock(
        id="pi_test_id",
        client_secret="pi_test_secret",
        status="requires_payment_method"
    )
    return mock

@pytest.fixture
def sample_user_data():
    """Sample user data for testing."""
    return {
        "email": "test@example.com",
        "password": "testpassword123",
        "first_name": "Test",
        "last_name": "User",
        "phone": "+254700000000"
    }

@pytest.fixture
def sample_product_data():
    """Sample product data for testing."""
    return {
        "sku": "TEST-SKU-001",
        "name": "Test Product",
        "slug": "test-product",
        "description": "A test product for testing",
        "price": 1000.00,
        "currency": "KES",
        "category_id": 1
    }

@pytest.fixture
def sample_order_data():
    """Sample order data for testing."""
    return {
        "delivery_method": "local_pickup",
        "currency": "KES",
        "notes": "Test order"
    }
