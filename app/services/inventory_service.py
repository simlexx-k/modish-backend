"""
Inventory management service for Modish Mix Store Backend
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import selectinload
from typing import List, Optional, Dict, Tuple
from datetime import datetime, timedelta
import asyncio

from app.models.product import Product, InventoryHistory, StockReservation, InventoryStatus
from app.models.order import Order, OrderItem
from app.schemas.product import ProductInventoryUpdate, LowStockAlert
from app.core.logging import get_logger

logger = get_logger(__name__)

class InventoryService:
    """Service for managing product inventory"""
    
    @staticmethod
    async def update_product_inventory(
        db: AsyncSession,
        product_id: int,
        quantity_change: int,
        transaction_type: str,
        reference_id: Optional[str] = None,
        reference_type: Optional[str] = None,
        notes: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> Dict[str, any]:
        """
        Update product inventory and create history record
        
        Args:
            db: Database session
            product_id: Product ID to update
            quantity_change: Positive for additions, negative for reductions
            transaction_type: Type of transaction (purchase, sale, adjustment, reservation)
            reference_id: Related order ID or reference
            reference_type: Type of reference
            notes: Additional notes
            user_id: User performing the action
            
        Returns:
            Dict with update results
        """
        try:
            # Get current product inventory
            result = await db.execute(
                select(Product).where(Product.id == product_id)
            )
            product = result.scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            # Calculate new quantities
            previous_quantity = product.stock_quantity
            new_quantity = previous_quantity + quantity_change
            
            # Validate quantities
            if new_quantity < 0 and not product.allow_backorders:
                raise ValueError(f"Insufficient stock for product {product_id}")
            
            # Update product inventory
            product.stock_quantity = max(0, new_quantity)
            product.updated_at = datetime.utcnow()
            
            # Update inventory status
            product.inventory_status = InventoryService._calculate_inventory_status(
                product.stock_quantity, product.low_stock_threshold
            )
            
            # Create inventory history record
            history = InventoryHistory(
                product_id=product_id,
                transaction_type=transaction_type,
                quantity_change=quantity_change,
                previous_quantity=previous_quantity,
                new_quantity=product.stock_quantity,
                reference_id=reference_id,
                reference_type=reference_type,
                notes=notes,
                created_by=user_id
            )
            
            db.add(history)
            await db.commit()
            
            logger.info(f"Inventory updated for product {product_id}: {quantity_change} units")
            
            return {
                "success": True,
                "product_id": product_id,
                "previous_quantity": previous_quantity,
                "new_quantity": product.stock_quantity,
                "inventory_status": product.inventory_status.value
            }
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error updating inventory for product {product_id}: {e}")
            raise
    
    @staticmethod
    async def reserve_stock(
        db: AsyncSession,
        product_id: int,
        order_id: int,
        quantity: int,
        reservation_duration_hours: int = 24
    ) -> Optional[StockReservation]:
        """
        Reserve stock for an order
        
        Args:
            db: Database session
            product_id: Product ID to reserve
            order_id: Order ID
            quantity: Quantity to reserve
            reservation_duration_hours: How long to hold the reservation
            
        Returns:
            StockReservation object if successful, None otherwise
        """
        try:
            # Check if enough stock is available
            result = await db.execute(
                select(Product).where(Product.id == product_id)
            )
            product = result.scalar_one_or_none()
            
            if not product:
                return None
            
            available_quantity = product.stock_quantity - product.reserved_quantity
            
            if available_quantity < quantity and not product.allow_backorders:
                return None
            
            # Create reservation
            reservation = StockReservation(
                product_id=product_id,
                order_id=order_id,
                quantity_reserved=quantity,
                reservation_expires_at=datetime.utcnow() + timedelta(hours=reservation_duration_hours),
                status="active"
            )
            
            # Update product reserved quantity
            product.reserved_quantity += quantity
            product.updated_at = datetime.utcnow()
            
            db.add(reservation)
            await db.commit()
            
            logger.info(f"Stock reserved: {quantity} units for product {product_id}, order {order_id}")
            return reservation
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error reserving stock for product {product_id}: {e}")
            return None
    
    @staticmethod
    async def release_stock_reservation(
        db: AsyncSession,
        reservation_id: int
    ) -> bool:
        """
        Release a stock reservation
        
        Args:
            db: Database session
            reservation_id: Reservation ID to release
            
        Returns:
            True if successful, False otherwise
        """
        try:
            result = await db.execute(
                select(StockReservation).where(StockReservation.id == reservation_id)
            )
            reservation = result.scalar_one_or_none()
            
            if not reservation or reservation.status != "active":
                return False
            
            # Update product reserved quantity
            product_result = await db.execute(
                select(Product).where(Product.id == reservation.product_id)
            )
            product = product_result.scalar_one_or_none()
            
            if product:
                product.reserved_quantity = max(0, product.reserved_quantity - reservation.quantity_reserved)
                product.updated_at = datetime.utcnow()
            
            # Update reservation status
            reservation.status = "cancelled"
            reservation.updated_at = datetime.utcnow()
            
            await db.commit()
            
            logger.info(f"Stock reservation {reservation_id} released")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error releasing stock reservation {reservation_id}: {e}")
            return False
    
    @staticmethod
    async def fulfill_stock_reservation(
        db: AsyncSession,
        reservation_id: int
    ) -> bool:
        """
        Fulfill a stock reservation (convert to actual sale)
        
        Args:
            db: Database session
            reservation_id: Reservation ID to fulfill
            
        Returns:
            True if successful, False otherwise
        """
        try:
            result = await db.execute(
                select(StockReservation).where(StockReservation.id == reservation_id)
            )
            reservation = result.scalar_one_or_none()
            
            if not reservation or reservation.status != "active":
                return False
            
            # Update product quantities
            product_result = await db.execute(
                select(Product).where(Product.id == reservation.product_id)
            )
            product = product_result.scalar_one_or_none()
            
            if product:
                # Reduce stock and reserved quantities
                product.stock_quantity = max(0, product.stock_quantity - reservation.quantity_reserved)
                product.reserved_quantity = max(0, product.reserved_quantity - reservation.quantity_reserved)
                product.updated_at = datetime.utcnow()
                
                # Update inventory status
                product.inventory_status = InventoryService._calculate_inventory_status(
                    product.stock_quantity, product.low_stock_threshold
                )
            
            # Update reservation status
            reservation.status = "fulfilled"
            reservation.updated_at = datetime.utcnow()
            
            # Create inventory history record
            history = InventoryHistory(
                product_id=reservation.product_id,
                transaction_type="sale",
                quantity_change=-reservation.quantity_reserved,
                previous_quantity=product.stock_quantity + reservation.quantity_reserved if product else 0,
                new_quantity=product.stock_quantity if product else 0,
                reference_id=str(reservation.order_id),
                reference_type="order",
                notes="Stock reservation fulfilled",
                created_by=None
            )
            
            db.add(history)
            await db.commit()
            
            logger.info(f"Stock reservation {reservation_id} fulfilled")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error fulfilling stock reservation {reservation_id}: {e}")
            return False
    
    @staticmethod
    async def get_low_stock_alerts(
        db: AsyncSession,
        threshold_multiplier: float = 1.0
    ) -> List[LowStockAlert]:
        """
        Get products with low stock
        
        Args:
            db: Database session
            threshold_multiplier: Multiply threshold by this factor for alerts
            
        Returns:
            List of low stock alerts
        """
        try:
            # Get products with low stock
            result = await db.execute(
                select(Product).where(
                    and_(
                        Product.is_active == True,
                        or_(
                            Product.stock_quantity <= Product.low_stock_threshold * threshold_multiplier,
                            Product.inventory_status.in_([InventoryStatus.LOW_STOCK, InventoryStatus.OUT_OF_STOCK])
                        )
                    )
                )
            )
            products = result.scalars().all()
            
            alerts = []
            for product in products:
                # Calculate alert level
                if product.stock_quantity == 0:
                    alert_level = "critical"
                elif product.stock_quantity <= product.low_stock_threshold * 0.5:
                    alert_level = "urgent"
                else:
                    alert_level = "warning"
                
                alert = LowStockAlert(
                    product_id=product.id,
                    sku=product.sku,
                    name=product.name,
                    current_stock=product.stock_quantity,
                    threshold=product.low_stock_threshold,
                    alert_level=alert_level
                )
                alerts.append(alert)
            
            return alerts
            
        except Exception as e:
            logger.error(f"Error getting low stock alerts: {e}")
            return []
    
    @staticmethod
    async def get_inventory_summary(
        db: AsyncSession
    ) -> Dict[str, any]:
        """
        Get overall inventory summary
        
        Args:
            db: Database session
            
        Returns:
            Inventory summary statistics
        """
        try:
            # Get total counts
            total_products = await db.scalar(select(func.count(Product.id)))
            active_products = await db.scalar(
                select(func.count(Product.id)).where(Product.is_active == True)
            )
            
            # Get inventory status counts
            in_stock = await db.scalar(
                select(func.count(Product.id)).where(Product.inventory_status == InventoryStatus.IN_STOCK)
            )
            low_stock = await db.scalar(
                select(func.count(Product.id)).where(Product.inventory_status == InventoryStatus.LOW_STOCK)
            )
            out_of_stock = await db.scalar(
                select(func.count(Product.id)).where(Product.inventory_status == InventoryStatus.OUT_OF_STOCK)
            )
            
            # Get total stock values
            stock_value_result = await db.execute(
                select(func.sum(Product.stock_quantity * Product.price))
                .where(Product.is_active == True)
            )
            total_stock_value = stock_value_result.scalar() or 0
            
            # Get low stock alerts
            low_stock_alerts = await InventoryService.get_low_stock_alerts(db)
            
            return {
                "total_products": total_products,
                "active_products": active_products,
                "in_stock": in_stock,
                "low_stock": low_stock,
                "out_of_stock": out_of_stock,
                "total_stock_value": float(total_stock_value),
                "low_stock_alerts_count": len(low_stock_alerts),
                "low_stock_alerts": low_stock_alerts
            }
            
        except Exception as e:
            logger.error(f"Error getting inventory summary: {e}")
            return {}
    
    @staticmethod
    def _calculate_inventory_status(
        stock_quantity: int,
        low_stock_threshold: int
    ) -> InventoryStatus:
        """
        Calculate inventory status based on stock quantity and threshold
        
        Args:
            stock_quantity: Current stock quantity
            low_stock_threshold: Low stock threshold
            
        Returns:
            InventoryStatus enum value
        """
        if stock_quantity == 0:
            return InventoryStatus.OUT_OF_STOCK
        elif stock_quantity <= low_stock_threshold:
            return InventoryStatus.LOW_STOCK
        else:
            return InventoryStatus.IN_STOCK
    
    @staticmethod
    async def cleanup_expired_reservations(db: AsyncSession) -> int:
        """
        Clean up expired stock reservations
        
        Args:
            db: Database session
            
        Returns:
            Number of reservations cleaned up
        """
        try:
            # Get expired reservations
            expired_time = datetime.utcnow()
            result = await db.execute(
                select(StockReservation).where(
                    and_(
                        StockReservation.status == "active",
                        StockReservation.reservation_expires_at < expired_time
                    )
                )
            )
            expired_reservations = result.scalars().all()
            
            cleaned_count = 0
            for reservation in expired_reservations:
                if await InventoryService.release_stock_reservation(db, reservation.id):
                    cleaned_count += 1
            
            logger.info(f"Cleaned up {cleaned_count} expired stock reservations")
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Error cleaning up expired reservations: {e}")
            return 0

# Global instance
inventory_service = InventoryService()
