"""
Coupon and discount service for Modish Mix Store Backend
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import selectinload
from typing import List, Optional, Dict, Tuple, Any
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import json
import uuid
import random
import string

from app.models.coupon import Coupon, CouponUsage, DiscountRule, DiscountType, CouponStatus
from app.models.user import User
from app.models.order import Order
from app.schemas.coupon import (
    CouponCreate, CouponUpdate, CouponValidationRequest, CouponApplicationRequest,
    DiscountCalculation, CouponAnalytics
)
from app.core.logging import get_logger

logger = get_logger(__name__)

class CouponService:
    """Service for managing coupons and discounts"""
    
    @staticmethod
    async def generate_coupon_code(
        prefix: str = "COUPON",
        length: int = 8,
        existing_codes: Optional[List[str]] = None
    ) -> str:
        """
        Generate a unique coupon code
        
        Args:
            prefix: Prefix for the coupon code
            length: Length of the random part
            existing_codes: List of existing codes to avoid duplicates
            
        Returns:
            Unique coupon code
        """
        existing_codes = existing_codes or []
        
        while True:
            # Generate random part
            random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))
            code = f"{prefix}{random_part}"
            
            if code not in existing_codes:
                return code
    
    @staticmethod
    async def create_coupon(
        db: AsyncSession,
        coupon_data: CouponCreate,
        user_id: int
    ) -> Coupon:
        """
        Create a new coupon
        
        Args:
            db: Database session
            coupon_data: Coupon creation data
            user_id: User ID creating the coupon
            
        Returns:
            Created Coupon object
        """
        try:
            # Check if coupon code already exists
            existing_result = await db.execute(
                select(Coupon).where(Coupon.code == coupon_data.code)
            )
            if existing_result.scalar_one_or_none():
                raise ValueError(f"Coupon code {coupon_data.code} already exists")
            
            # Create coupon
            coupon = Coupon(
                **coupon_data.dict(),
                created_by=user_id
            )
            
            # Convert lists to JSON strings
            if coupon_data.applicable_products:
                coupon.applicable_products = json.dumps(coupon_data.applicable_products)
            if coupon_data.applicable_categories:
                coupon.applicable_categories = json.dumps(coupon_data.applicable_categories)
            if coupon_data.applicable_user_types:
                coupon.applicable_user_types = json.dumps(coupon_data.applicable_user_types)
            
            db.add(coupon)
            await db.commit()
            await db.refresh(coupon)
            
            logger.info(f"Coupon created: {coupon.code} by user {user_id}")
            return coupon
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating coupon: {e}")
            raise
    
    @staticmethod
    async def validate_coupon(
        db: AsyncSession,
        validation_request: CouponValidationRequest
    ) -> Dict[str, Any]:
        """
        Validate a coupon for use
        
        Args:
            db: Database session
            validation_request: Coupon validation request
            
        Returns:
            Validation result dictionary
        """
        try:
            # Get coupon by code
            result = await db.execute(
                select(Coupon).where(Coupon.code == validation_request.code.upper())
            )
            coupon = result.scalar_one_or_none()
            
            if not coupon:
                return {
                    "is_valid": False,
                    "error_message": "Invalid coupon code"
                }
            
            # Check if coupon is active
            if not coupon.is_active:
                return {
                    "is_valid": False,
                    "error_message": "Coupon is inactive"
                }
            
            # Check validity period
            now = datetime.utcnow()
            if now < coupon.valid_from:
                return {
                    "is_valid": False,
                    "error_message": "Coupon is not yet valid"
                }
            
            if coupon.valid_until and now > coupon.valid_until:
                return {
                    "is_valid": False,
                    "error_message": "Coupon has expired"
                }
            
            # Check usage limits
            if coupon.max_usage_count and coupon.current_usage_count >= coupon.max_usage_count:
                return {
                    "is_valid": False,
                    "error_message": "Coupon usage limit reached"
                }
            
            # Check minimum order amount
            if validation_request.order_amount < coupon.minimum_order_amount:
                return {
                    "is_valid": False,
                    "error_message": f"Minimum order amount of {coupon.minimum_order_amount} required"
                }
            
            # Check user-specific limits if user_id provided
            if validation_request.user_id and coupon.max_usage_per_user > 1:
                user_usage_count = await CouponService._get_user_coupon_usage_count(
                    db, validation_request.user_id, coupon.id
                )
                if user_usage_count >= coupon.max_usage_per_user:
                    return {
                        "is_valid": False,
                        "error_message": "You have already used this coupon maximum times"
                    }
            
            # Check first-time user restriction
            if coupon.first_time_user_only and validation_request.user_id:
                is_first_time = await CouponService._is_first_time_user(
                    db, validation_request.user_id
                )
                if not is_first_time:
                    return {
                        "is_valid": False,
                        "error_message": "This coupon is only for first-time users"
                    }
            
            # Check product/category applicability
            if validation_request.product_ids or validation_request.category_ids:
                is_applicable = await CouponService._check_coupon_applicability(
                    coupon, validation_request.product_ids, validation_request.category_ids
                )
                if not is_applicable:
                    return {
                        "is_valid": False,
                        "error_message": "Coupon not applicable to selected items"
                    }
            
            # Calculate discount
            discount_calculation = await CouponService._calculate_discount(
                validation_request.order_amount, coupon
            )
            
            return {
                "is_valid": True,
                "coupon": coupon,
                "discount_amount": discount_calculation["calculated_discount"],
                "order_amount_after_discount": discount_calculation["final_amount"],
                "warnings": []
            }
            
        except Exception as e:
            logger.error(f"Error validating coupon: {e}")
            return {
                "is_valid": False,
                "error_message": "Error validating coupon"
            }
    
    @staticmethod
    async def apply_coupon(
        db: AsyncSession,
        application_request: CouponApplicationRequest
    ) -> Dict[str, Any]:
        """
        Apply a coupon to an order
        
        Args:
            db: Database session
            application_request: Coupon application request
            
        Returns:
            Application result dictionary
        """
        try:
            # Get coupon
            result = await db.execute(
                select(Coupon).where(Coupon.id == application_request.coupon_id)
            )
            coupon = result.scalar_one_or_none()
            
            if not coupon:
                return {
                    "success": False,
                    "error_message": "Coupon not found"
                }
            
            # Get order
            order_result = await db.execute(
                select(Order).where(Order.id == application_request.order_id)
            )
            order = order_result.scalar_one_or_none()
            
            if not order:
                return {
                    "success": False,
                    "error_message": "Order not found"
                }
            
            # Validate coupon for this order
            validation_request = CouponValidationRequest(
                code=coupon.code,
                order_amount=order.total_amount,
                user_id=application_request.user_id,
                product_ids=[item.product_id for item in order.items],
                category_ids=[]
            )
            
            validation_result = await CouponService.validate_coupon(db, validation_request)
            
            if not validation_result["is_valid"]:
                return {
                    "success": False,
                    "error_message": validation_result["error_message"]
                }
            
            # Create coupon usage record
            coupon_usage = CouponUsage(
                coupon_id=coupon.id,
                user_id=application_request.user_id,
                order_id=application_request.order_id,
                discount_amount=validation_result["discount_amount"],
                order_amount=order.total_amount,
                order_amount_after_discount=validation_result["order_amount_after_discount"],
                ip_address=application_request.ip_address,
                user_agent=application_request.user_agent
            )
            
            # Update coupon usage count
            coupon.current_usage_count += 1
            coupon.updated_at = datetime.utcnow()
            
            # Update order with discount
            order.discount_amount = validation_result["discount_amount"]
            order.total_amount_after_discount = validation_result["order_amount_after_discount"]
            order.updated_at = datetime.utcnow()
            
            db.add(coupon_usage)
            await db.commit()
            await db.refresh(coupon_usage)
            
            logger.info(f"Coupon {coupon.code} applied to order {application_request.order_id}")
            
            return {
                "success": True,
                "coupon_usage": coupon_usage,
                "discount_amount": validation_result["discount_amount"],
                "order_amount_after_discount": validation_result["order_amount_after_discount"]
            }
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error applying coupon: {e}")
            return {
                "success": False,
                "error_message": "Error applying coupon"
            }
    
    @staticmethod
    async def _calculate_discount(
        order_amount: Decimal,
        coupon: Coupon
    ) -> Dict[str, Any]:
        """
        Calculate discount amount for an order
        
        Args:
            order_amount: Order amount before discount
            coupon: Coupon to apply
            
        Returns:
            Discount calculation dictionary
        """
        calculated_discount = Decimal('0')
        
        if coupon.discount_type == DiscountType.PERCENTAGE:
            calculated_discount = (order_amount * coupon.discount_value / 100).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            
            # Apply maximum discount cap if set
            if coupon.maximum_discount_amount:
                calculated_discount = min(calculated_discount, coupon.maximum_discount_amount)
        
        elif coupon.discount_type == DiscountType.FIXED_AMOUNT:
            calculated_discount = min(coupon.discount_value, order_amount)
        
        elif coupon.discount_type == DiscountType.FREE_SHIPPING:
            # TODO: Implement shipping cost calculation
            calculated_discount = Decimal('0')
        
        final_amount = max(Decimal('0'), order_amount - calculated_discount)
        savings_percentage = (calculated_discount / order_amount * 100) if order_amount > 0 else 0
        
        return {
            "calculated_discount": calculated_discount,
            "final_amount": final_amount,
            "savings_percentage": float(savings_percentage)
        }
    
    @staticmethod
    async def _get_user_coupon_usage_count(
        db: AsyncSession,
        user_id: int,
        coupon_id: int
    ) -> int:
        """Get user's usage count for a specific coupon"""
        result = await db.scalar(
            select(func.count(CouponUsage.id))
            .where(and_(CouponUsage.user_id == user_id, CouponUsage.coupon_id == coupon_id))
        )
        return result or 0
    
    @staticmethod
    async def _is_first_time_user(
        db: AsyncSession,
        user_id: int
    ) -> bool:
        """Check if user is a first-time user (no previous orders)"""
        result = await db.scalar(
            select(func.count(Order.id))
            .where(and_(Order.user_id == user_id, Order.status.in_(["paid", "fulfilled", "delivered"])))
        )
        return (result or 0) == 0
    
    @staticmethod
    async def _check_coupon_applicability(
        coupon: Coupon,
        product_ids: Optional[List[int]],
        category_ids: Optional[List[int]]
    ) -> bool:
        """Check if coupon is applicable to given products/categories"""
        # Check product applicability
        if coupon.applicable_products and product_ids:
            try:
                applicable_products = json.loads(coupon.applicable_products)
                if not any(pid in applicable_products for pid in product_ids):
                    return False
            except json.JSONDecodeError:
                return False
        
        # Check category applicability
        if coupon.applicable_categories and category_ids:
            try:
                applicable_categories = json.loads(coupon.applicable_categories)
                if not any(cid in applicable_categories for cid in category_ids):
                    return False
            except json.JSONDecodeError:
                return False
        
        return True
    
    @staticmethod
    async def get_coupon_analytics(
        db: AsyncSession,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None
    ) -> CouponAnalytics:
        """
        Get coupon analytics
        
        Args:
            db: Database session
            period_start: Start of period
            period_end: End of period
            
        Returns:
            Coupon analytics
        """
        try:
            # Build conditions
            conditions = []
            if period_start:
                conditions.append(Coupon.created_at >= period_start)
            if period_end:
                conditions.append(Coupon.created_at <= period_end)
            
            # Get coupon counts
            query = select(Coupon)
            if conditions:
                query = query.where(and_(*conditions))
            
            result = await db.execute(query)
            coupons = result.scalars().all()
            
            total_coupons = len(coupons)
            active_coupons = sum(1 for c in coupons if c.is_active)
            expired_coupons = sum(1 for c in coupons if c.valid_until and c.valid_until < datetime.utcnow())
            
            # Get usage statistics
            usage_query = select(CouponUsage)
            if conditions:
                usage_query = usage_query.where(and_(*conditions))
            
            usage_result = await db.execute(usage_query)
            usages = usage_result.scalars().all()
            
            total_usage = len(usages)
            total_discount_given = sum(u.discount_amount for u in usages)
            average_discount_per_usage = total_discount_given / total_usage if total_usage > 0 else Decimal('0')
            
            # Get most popular coupon
            most_popular = None
            if usages:
                usage_by_coupon = {}
                for usage in usages:
                    usage_by_coupon[usage.coupon_id] = usage_by_coupon.get(usage.coupon_id, 0) + 1
                
                if usage_by_coupon:
                    most_popular_coupon_id = max(usage_by_coupon, key=usage_by_coupon.get)
                    most_popular_result = await db.execute(
                        select(Coupon.code).where(Coupon.id == most_popular_coupon_id)
                    )
                    most_popular = most_popular_result.scalar()
            
            # Get usage by type
            usage_by_type = {}
            for coupon in coupons:
                discount_type = coupon.discount_type.value
                usage_by_type[discount_type] = usage_by_type.get(discount_type, 0) + 1
            
            # Calculate revenue impact (negative as it's money given away)
            revenue_impact = -total_discount_given
            
            return CouponAnalytics(
                total_coupons=total_coupons,
                active_coupons=active_coupons,
                expired_coupons=expired_coupons,
                total_usage=total_usage,
                total_discount_given=total_discount_given,
                average_discount_per_usage=average_discount_per_usage,
                most_popular_coupon=most_popular,
                usage_by_type=usage_by_type,
                revenue_impact=revenue_impact
            )
            
        except Exception as e:
            logger.error(f"Error getting coupon analytics: {e}")
            return CouponAnalytics(
                total_coupons=0,
                active_coupons=0,
                expired_coupons=0,
                total_usage=0,
                total_discount_given=Decimal('0'),
                average_discount_per_usage=Decimal('0'),
                most_popular_coupon=None,
                usage_by_type={},
                revenue_impact=Decimal('0')
            )

# Global instance
coupon_service = CouponService()
