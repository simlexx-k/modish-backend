"""
Inventory management endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from datetime import datetime

from app.db.database import get_db
from app.models.user import User
from app.models.product import Product, InventoryHistory, StockReservation
from app.schemas.product import (
    ProductInventoryUpdate, ProductInventoryResponse, InventoryHistoryResponse,
    StockReservationResponse, LowStockAlert
)
from app.services.inventory_service import inventory_service
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# User endpoints (authenticated)
@router.get("/products/{product_id}/inventory", response_model=ProductInventoryResponse)
async def get_product_inventory(
    product_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get inventory information for a specific product"""
    try:
        result = await db.execute(
            select(Product).where(Product.id == product_id)
        )
        product = result.scalar_one_or_none()
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        available_quantity = max(0, product.stock_quantity - product.reserved_quantity)
        
        return ProductInventoryResponse(
            product_id=product.id,
            sku=product.sku,
            name=product.name,
            stock_quantity=product.stock_quantity,
            reserved_quantity=product.reserved_quantity,
            available_quantity=available_quantity,
            low_stock_threshold=product.low_stock_threshold,
            max_stock_level=product.max_stock_level,
            inventory_status=product.inventory_status,
            allow_backorders=product.allow_backorders,
            backorder_quantity=product.backorder_quantity,
            last_updated=product.updated_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting product inventory: {e}")
        raise HTTPException(status_code=500, detail="Failed to get product inventory")

# Admin endpoints
@admin_router.get("/inventory/summary")
async def get_inventory_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get overall inventory summary (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        summary = await inventory_service.get_inventory_summary(db)
        return summary
    except Exception as e:
        logger.error(f"Error getting inventory summary: {e}")
        raise HTTPException(status_code=500, detail="Failed to get inventory summary")

@admin_router.get("/inventory/low-stock-alerts", response_model=List[LowStockAlert])
async def get_low_stock_alerts(
    threshold_multiplier: float = Query(1.0, ge=0.1, le=5.0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get low stock alerts (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        alerts = await inventory_service.get_low_stock_alerts(db, threshold_multiplier)
        return alerts
    except Exception as e:
        logger.error(f"Error getting low stock alerts: {e}")
        raise HTTPException(status_code=500, detail="Failed to get low stock alerts")

@admin_router.patch("/products/{product_id}/inventory", response_model=dict)
async def update_product_inventory(
    product_id: int,
    inventory_data: ProductInventoryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update product inventory (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Get current product
        result = await db.execute(
            select(Product).where(Product.id == product_id)
        )
        product = result.scalar_one_or_none()
        
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        # Calculate quantity change if stock_quantity is provided
        quantity_change = 0
        if inventory_data.stock_quantity is not None:
            quantity_change = inventory_data.stock_quantity - product.stock_quantity
        
        # Update inventory
        if quantity_change != 0:
            await inventory_service.update_product_inventory(
                db=db,
                product_id=product_id,
                quantity_change=quantity_change,
                transaction_type="manual_adjustment",
                notes=inventory_data.notes,
                user_id=current_user.id
            )
        
        # Update other fields
        if inventory_data.low_stock_threshold is not None:
            product.low_stock_threshold = inventory_data.low_stock_threshold
        
        if inventory_data.max_stock_level is not None:
            product.max_stock_level = inventory_data.max_stock_level
        
        if inventory_data.allow_backorders is not None:
            product.allow_backorders = inventory_data.allow_backorders
        
        product.updated_at = datetime.utcnow()
        
        await db.commit()
        
        logger.info(f"Inventory updated for product {product_id} by admin {current_user.id}")
        
        return {
            "success": True,
            "message": "Product inventory updated successfully",
            "product_id": product_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating product inventory: {e}")
        raise HTTPException(status_code=500, detail="Failed to update product inventory")

@admin_router.post("/products/{product_id}/inventory/adjust", response_model=dict)
async def adjust_product_inventory(
    product_id: int,
    quantity_change: int = Query(..., description="Positive for additions, negative for reductions"),
    transaction_type: str = Query(..., description="Type of adjustment: purchase, sale, adjustment, etc."),
    reference_id: Optional[str] = Query(None, description="Related reference ID"),
    reference_type: Optional[str] = Query(None, description="Type of reference"),
    notes: Optional[str] = Query(None, description="Additional notes"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Adjust product inventory (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        result = await inventory_service.update_product_inventory(
            db=db,
            product_id=product_id,
            quantity_change=quantity_change,
            transaction_type=transaction_type,
            reference_id=reference_id,
            reference_type=reference_type,
            notes=notes,
            user_id=current_user.id
        )
        
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error adjusting product inventory: {e}")
        raise HTTPException(status_code=500, detail="Failed to adjust product inventory")

@admin_router.get("/inventory/history", response_model=List[InventoryHistoryResponse])
async def get_inventory_history(
    product_id: Optional[int] = Query(None),
    transaction_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get inventory history (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Build query
        query = select(InventoryHistory).options(selectinload(InventoryHistory.product))
        
        if product_id:
            query = query.where(InventoryHistory.product_id == product_id)
        
        if transaction_type:
            query = query.where(InventoryHistory.transaction_type == transaction_type)
        
        query = query.order_by(InventoryHistory.created_at.desc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        result = await db.execute(query)
        history = result.scalars().all()
        
        return history
        
    except Exception as e:
        logger.error(f"Error getting inventory history: {e}")
        raise HTTPException(status_code=500, detail="Failed to get inventory history")

@admin_router.get("/inventory/reservations", response_model=List[StockReservationResponse])
async def get_stock_reservations(
    product_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get stock reservations (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Build query
        query = select(StockReservation).options(selectinload(StockReservation.product))
        
        if product_id:
            query = query.where(StockReservation.product_id == product_id)
        
        if status:
            query = query.where(StockReservation.status == status)
        
        query = query.order_by(StockReservation.created_at.desc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        result = await db.execute(query)
        reservations = result.scalars().all()
        
        return reservations
        
    except Exception as e:
        logger.error(f"Error getting stock reservations: {e}")
        raise HTTPException(status_code=500, detail="Failed to get stock reservations")

@admin_router.post("/inventory/reservations/{reservation_id}/fulfill", response_model=dict)
async def fulfill_stock_reservation(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fulfill a stock reservation (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        success = await inventory_service.fulfill_stock_reservation(db, reservation_id)
        
        if success:
            return {
                "success": True,
                "message": "Stock reservation fulfilled successfully",
                "reservation_id": reservation_id
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to fulfill stock reservation")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fulfilling stock reservation: {e}")
        raise HTTPException(status_code=500, detail="Failed to fulfill stock reservation")

@admin_router.post("/inventory/reservations/{reservation_id}/release", response_model=dict)
async def release_stock_reservation(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Release a stock reservation (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        success = await inventory_service.release_stock_reservation(db, reservation_id)
        
        if success:
            return {
                "success": True,
                "message": "Stock reservation released successfully",
                "reservation_id": reservation_id
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to release stock reservation")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error releasing stock reservation: {e}")
        raise HTTPException(status_code=500, detail="Failed to release stock reservation")

@admin_router.post("/inventory/cleanup", response_model=dict)
async def cleanup_expired_reservations(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Clean up expired stock reservations (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Run cleanup in background
        background_tasks.add_task(inventory_service.cleanup_expired_reservations, db)
        
        return {
            "success": True,
            "message": "Cleanup task started in background"
        }
        
    except Exception as e:
        logger.error(f"Error starting cleanup task: {e}")
        raise HTTPException(status_code=500, detail="Failed to start cleanup task")

@admin_router.get("/inventory/export")
async def export_inventory_data(
    format: str = Query("csv", description="Export format: csv, json"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Export inventory data (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Get all products with inventory data
        result = await db.execute(
            select(Product).where(Product.is_active == True)
        )
        products = result.scalars().all()
        
        if format.lower() == "json":
            inventory_data = []
            for product in products:
                available_quantity = max(0, product.stock_quantity - product.reserved_quantity)
                inventory_data.append({
                    "product_id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "stock_quantity": product.stock_quantity,
                    "reserved_quantity": product.reserved_quantity,
                    "available_quantity": available_quantity,
                    "low_stock_threshold": product.low_stock_threshold,
                    "max_stock_level": product.max_stock_level,
                    "inventory_status": product.inventory_status.value,
                    "price": float(product.price),
                    "currency": product.currency,
                    "last_updated": product.updated_at.isoformat()
                })
            
            return {
                "format": "json",
                "data": inventory_data,
                "exported_at": datetime.utcnow().isoformat(),
                "total_products": len(inventory_data)
            }
        
        else:  # CSV format
            # For now, return JSON with CSV structure
            # TODO: Implement actual CSV generation
            return {
                "format": "csv",
                "message": "CSV export not yet implemented",
                "exported_at": datetime.utcnow().isoformat()
            }
        
    except Exception as e:
        logger.error(f"Error exporting inventory data: {e}")
        raise HTTPException(status_code=500, detail="Failed to export inventory data")
