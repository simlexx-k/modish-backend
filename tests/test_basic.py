"""
Basic test to verify FastAPI setup
"""

import asyncio
import sys
import os

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

async def test_imports():
    """Test that all modules can be imported"""
    try:
        from app.main import app
        from app.core.config import settings
        from app.core.logging import setup_logging
        from app.db.database import get_db, check_db_health
        from app.models.user import User, UserRole
        from app.models.product import Product, Category
        from app.models.order import Order, OrderItem
        from app.models.payment import Payment, PaymentStatus
        from app.models.currency import Currency, ExchangeRate
        from app.schemas.user import UserCreate, UserResponse
        from app.schemas.product import ProductCreate, ProductResponse
        from app.schemas.order import OrderCreate, OrderResponse
        from app.schemas.payment import PaymentCreate, PaymentResponse
        from app.schemas.currency import CurrencyResponse
        
        print("✅ All imports successful!")
        print(f"✅ App title: {app.title}")
        print(f"✅ Environment: {settings.ENVIRONMENT}")
        print(f"✅ Debug mode: {settings.DEBUG}")
        
        return True
        
    except Exception as e:
        print(f"❌ Import error: {e}")
        return False

async def test_app_creation():
    """Test that the FastAPI app can be created"""
    try:
        from app.main import app
        
        # Check if app has the expected attributes
        assert hasattr(app, 'title')
        assert hasattr(app, 'version')
        assert hasattr(app, 'description')
        
        print("✅ FastAPI app creation successful!")
        return True
        
    except Exception as e:
        print(f"❌ App creation error: {e}")
        return False

async def main():
    """Run all tests"""
    print("🚀 Testing Modish Mix Store Backend Setup...")
    print("=" * 50)
    
    # Test imports
    imports_ok = await test_imports()
    
    # Test app creation
    app_ok = await test_app_creation()
    
    print("=" * 50)
    if imports_ok and app_ok:
        print("🎉 All tests passed! Backend is ready to run.")
        print("\n📋 Next steps:")
        print("1. Start the database: docker-compose up -d postgres redis")
        print("2. Run the app: uvicorn app.main:app --reload")
        print("3. Access API docs: http://localhost:8000/docs")
    else:
        print("❌ Some tests failed. Please check the errors above.")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
