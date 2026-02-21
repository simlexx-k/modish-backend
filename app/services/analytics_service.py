"""
Analytics Service for Modish Mix Store Backend
Provides business intelligence, reporting, and analytics capabilities
"""

import asyncio
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import select, func, and_, desc, extract
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.order import Order, OrderStatus
from app.models.product import Product
from app.models.user import User
from app.models.payment import Payment, PaymentStatus
from app.models.review import Review
from app.models.coupon import Coupon, CouponUsage
from app.models.product_variants import ProductVariant
from app.models.product_media import ProductMedia
from app.core.logging import get_logger

logger = get_logger(__name__)

class AnalyticsService:
    """Service for business analytics and reporting"""
    
    @staticmethod
    async def get_sales_analytics(
        db: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        currency: str = "KES"
    ) -> Dict[str, Any]:
        """Get comprehensive sales analytics"""
        try:
            # Set default date range if not provided
            if not start_date:
                start_date = datetime.now() - timedelta(days=30)
            if not end_date:
                end_date = datetime.now()
            
            # Base query for orders in date range
            base_query = select(Order).where(
                and_(
                    Order.created_at >= start_date,
                    Order.created_at <= end_date,
                    Order.status.in_([OrderStatus.PAID.value, OrderStatus.FULFILLED.value])
                )
            )
            
            # Total sales
            total_sales_result = await db.execute(
                base_query.with_only_columns(func.sum(Order.total_amount))
            )
            total_sales = total_sales_result.scalar() or Decimal('0')
            
            # Total orders
            total_orders_result = await db.execute(
                base_query.with_only_columns(func.count(Order.id))
            )
            total_orders = total_orders_result.scalar() or 0
            
            # Average order value
            avg_order_value = total_sales / total_orders if total_orders > 0 else Decimal('0')
            
            return {
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                },
                "summary": {
                    "total_sales": float(total_sales),
                    "total_orders": total_orders,
                    "average_order_value": float(avg_order_value),
                    "currency": currency
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting sales analytics: {e}")
            raise
    
    @staticmethod
    async def get_customer_analytics(
        db: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Get customer behavior and analytics"""
        try:
            if not start_date:
                start_date = datetime.now() - timedelta(days=30)
            if not end_date:
                end_date = datetime.now()
            
            # New customers
            new_customers_result = await db.execute(
                select(func.count(User.id))
                .where(
                    and_(
                        User.created_at >= start_date,
                        User.created_at <= end_date
                    )
                )
            )
            new_customers = new_customers_result.scalar() or 0
            
            # Active customers (made orders)
            active_customers_result = await db.execute(
                select(func.count(func.distinct(Order.user_id)))
                .where(
                    and_(
                        Order.created_at >= start_date,
                        Order.created_at <= end_date,
                        Order.status.in_([OrderStatus.PAID.value, OrderStatus.FULFILLED.value])
                    )
                )
            )
            active_customers = active_customers_result.scalar() or 0
            
            return {
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                },
                "customer_segments": {
                    "new_customers": new_customers,
                    "active_customers": active_customers,
                    "total_customers": new_customers + active_customers
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting customer analytics: {e}")
            raise
    
    @staticmethod
    async def get_dashboard_summary(
        db: AsyncSession,
        days: int = 30
    ) -> Dict[str, Any]:
        """Get comprehensive dashboard summary"""
        try:
            start_date = datetime.now() - timedelta(days=days)
            end_date = datetime.now()
            
            # Run analytics in parallel
            tasks = [
                AnalyticsService.get_sales_analytics(db, start_date, end_date),
                AnalyticsService.get_customer_analytics(db, start_date, end_date)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            sales_analytics = results[0] if not isinstance(results[0], Exception) else {}
            customer_analytics = results[1] if not isinstance(results[1], Exception) else {}
            
            return {
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "days": days
                },
                "sales": sales_analytics,
                "customers": customer_analytics,
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting dashboard summary: {e}")
            raise
    
    @staticmethod
    async def get_kra_compliance_report(
        db: AsyncSession,
        month: int,
        year: int
    ) -> Dict[str, Any]:
        """Get KRA compliance report for VAT filing"""
        try:
            start_date = datetime(year, month, 1)
            if month == 12:
                end_date = datetime(year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = datetime(year, month + 1, 1) - timedelta(days=1)
            
            # VAT calculations (16% standard rate)
            vat_rate = Decimal('0.16')
            
            # Total sales for the month
            total_sales_result = await db.execute(
                select(func.sum(Order.total_amount))
                .where(
                    and_(
                        Order.created_at >= start_date,
                        Order.created_at <= end_date,
                        Order.status.in_([OrderStatus.PAID.value, OrderStatus.FULFILLED.value])
                    )
                )
            )
            total_sales = total_sales_result.scalar() or Decimal('0')
            
            # VAT amount
            vat_amount = total_sales * vat_rate
            
            return {
                "period": {
                    "month": month,
                    "year": year,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                },
                "vat_summary": {
                    "total_sales": float(total_sales),
                    "vat_rate": float(vat_rate),
                    "vat_amount": float(vat_amount),
                    "net_vat_payable": float(vat_amount)
                },
                "compliance": {
                    "filing_deadline": (start_date + timedelta(days=20)).isoformat(),
                    "payment_deadline": (start_date + timedelta(days=20)).isoformat(),
                    "status": "pending" if vat_amount > 0 else "no_vat_due"
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting KRA compliance report: {e}")
            raise
