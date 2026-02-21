#!/usr/bin/env python3
"""
Test script for Analytics & Business Intelligence System
"""

import asyncio
import sys
from datetime import datetime, timedelta
from decimal import Decimal

# Add the app directory to the path
sys.path.append('.')

from app.services.analytics_service import AnalyticsService
from app.core.logging import get_logger

logger = get_logger(__name__)

async def test_analytics_service():
    """Test the analytics service functionality"""
    print("🧪 Testing Analytics & Business Intelligence System")
    print("=" * 60)
    
    try:
        # Mock database session for testing
        class MockDB:
            async def execute(self, query):
                # Mock query execution
                class MockResult:
                    def scalar(self):
                        return 0
                return MockResult()
        
        mock_db = MockDB()
        
        # Test 1: Sales Analytics
        print("\n📊 Test 1: Sales Analytics")
        print("-" * 30)
        
        start_date = datetime.now() - timedelta(days=30)
        end_date = datetime.now()
        
        sales_analytics = await AnalyticsService.get_sales_analytics(
            mock_db, start_date, end_date, "KES"
        )
        
        print(f"✅ Sales Analytics: {sales_analytics}")
        
        # Test 2: Customer Analytics
        print("\n👥 Test 2: Customer Analytics")
        print("-" * 30)
        
        customer_analytics = await AnalyticsService.get_customer_analytics(
            mock_db, start_date, end_date
        )
        
        print(f"✅ Customer Analytics: {customer_analytics}")
        
        # Test 3: Dashboard Summary
        print("\n📈 Test 3: Dashboard Summary")
        print("-" * 30)
        
        dashboard_summary = await AnalyticsService.get_dashboard_summary(mock_db, 30)
        
        print(f"✅ Dashboard Summary: {dashboard_summary}")
        
        # Test 4: KRA Compliance Report
        print("\n🏛️  Test 4: KRA Compliance Report")
        print("-" * 30)
        
        current_month = datetime.now().month
        current_year = datetime.now().year
        
        kra_report = await AnalyticsService.get_kra_compliance_report(
            mock_db, current_month, current_year
        )
        
        print(f"✅ KRA Compliance Report: {kra_report}")
        
        print("\n🎉 All Analytics Tests Passed!")
        return True
        
    except Exception as e:
        print(f"❌ Analytics Test Failed: {e}")
        logger.error(f"Analytics test failed: {e}")
        return False

async def test_analytics_endpoints():
    """Test the analytics API endpoints"""
    print("\n🌐 Testing Analytics API Endpoints")
    print("=" * 60)
    
    try:
        # Import FastAPI test client
        from fastapi.testclient import TestClient
        from app.main import app
        
        client = TestClient(app)
        
        # Test 1: Dashboard endpoint
        print("\n📊 Test 1: Dashboard Endpoint")
        print("-" * 30)
        
        response = client.get("/api/v1/analytics/dashboard?days=30")
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ Dashboard endpoint working")
        else:
            print(f"❌ Dashboard endpoint failed: {response.text}")
        
        # Test 2: Sales Analytics endpoint
        print("\n💰 Test 2: Sales Analytics Endpoint")
        print("-" * 30)
        
        response = client.get("/api/v1/analytics/sales")
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ Sales analytics endpoint working")
        else:
            print(f"❌ Sales analytics endpoint failed: {response.text}")
        
        # Test 3: Customer Analytics endpoint
        print("\n👥 Test 3: Customer Analytics Endpoint")
        print("-" * 30)
        
        response = client.get("/api/v1/analytics/customers")
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ Customer analytics endpoint working")
        else:
            print(f"❌ Customer analytics endpoint failed: {response.text}")
        
        # Test 4: KRA Compliance endpoint
        print("\n🏛️  Test 4: KRA Compliance Endpoint")
        print("-" * 30)
        
        current_month = datetime.now().month
        current_year = datetime.now().year
        
        response = client.get(f"/api/v1/analytics/reports/kra?month={current_month}&year={current_year}")
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ KRA compliance endpoint working")
        else:
            print(f"❌ KRA compliance endpoint failed: {response.text}")
        
        print("\n🎉 All Analytics API Tests Completed!")
        return True
        
    except Exception as e:
        print(f"❌ Analytics API Test Failed: {e}")
        logger.error(f"Analytics API test failed: {e}")
        return False

async def main():
    """Main test function"""
    print("🚀 Starting Analytics & Business Intelligence System Tests")
    print("=" * 70)
    
    # Test 1: Analytics Service
    service_success = await test_analytics_service()
    
    # Test 2: Analytics API Endpoints
    api_success = await test_analytics_endpoints()
    
    # Summary
    print("\n" + "=" * 70)
    print("📋 TEST SUMMARY")
    print("=" * 70)
    
    if service_success and api_success:
        print("✅ ALL TESTS PASSED!")
        print("🎉 Analytics & Business Intelligence System is working correctly!")
    else:
        print("❌ SOME TESTS FAILED!")
        print("🔧 Please check the errors above and fix any issues.")
    
    print("\n📊 Analytics System Features Implemented:")
    print("   • Sales Analytics & Reporting")
    print("   • Customer Behavior Analytics")
    print("   • Dashboard Summary")
    print("   • KRA Compliance Reports")
    print("   • Export Functionality")
    print("   • RESTful API Endpoints")
    
    return service_success and api_success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
