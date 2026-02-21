"""
Product Variants service for Modish Mix Store Backend
"""

import re
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.orm import selectinload
from decimal import Decimal
import logging

from app.models.product_variants import (
    ProductVariant, VariantAttribute, VariantAttributeValue,
    VariantInventoryHistory, VariantStockReservation
)
from app.models.product import Product, InventoryStatus
from app.schemas.product_variants import (
    ProductVariantCreate, VariantAttributeCreate, VariantAttributeValueCreate,
    ProductVariantUpdate, VariantAttributeUpdate, VariantAttributeValueUpdate,
    VariantSearchFilters, VariantAnalytics, VariantInventoryAnalytics
)

logger = logging.getLogger(__name__)

class ProductVariantsService:
    """Service for managing product variants"""
    
    @staticmethod
    async def generate_variant_sku(product_sku: str, variant_data: Dict[str, Any]) -> str:
        """Generate unique SKU for product variant"""
        # Create base SKU: PRODUCT-SKU-VARIANT1-VARIANT2
        variant_parts = []
        for key, value in variant_data.items():
            if isinstance(value, str):
                # Take first 3 characters of each variant value
                variant_parts.append(value[:3].upper())
        
        if variant_parts:
            variant_suffix = "-".join(variant_parts)
            return f"{product_sku}-{variant_suffix}"
        else:
            return f"{product_sku}-VAR"
    
    @staticmethod
    async def create_variant_attribute(
        db: AsyncSession,
        product_id: int,
        attribute_data: VariantAttributeCreate
    ) -> VariantAttribute:
        """Create a new variant attribute for a product"""
        try:
            # Check if attribute already exists for this product
            existing = await db.execute(
                select(VariantAttribute).where(
                    and_(
                        VariantAttribute.product_id == product_id,
                        VariantAttribute.attribute_name == attribute_data.attribute_name
                    )
                )
            )
            if existing.scalar_one_or_none():
                raise ValueError(f"Attribute '{attribute_data.attribute_name}' already exists for this product")
            
            attribute = VariantAttribute(
                product_id=product_id,
                **attribute_data.dict()
            )
            db.add(attribute)
            await db.commit()
            await db.refresh(attribute)
            
            logger.info(f"Created variant attribute '{attribute.attribute_name}' for product {product_id}")
            return attribute
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating variant attribute: {e}")
            raise
    
    @staticmethod
    async def create_variant_attribute_value(
        db: AsyncSession,
        attribute_id: int,
        value_data: VariantAttributeValueCreate
    ) -> VariantAttributeValue:
        """Create a new variant attribute value"""
        try:
            # Check if value already exists for this attribute
            existing = await db.execute(
                select(VariantAttributeValue).where(
                    and_(
                        VariantAttributeValue.attribute_id == attribute_id,
                        VariantAttributeValue.value == value_data.value
                    )
                )
            )
            if existing.scalar_one_or_none():
                raise ValueError(f"Value '{value_data.value}' already exists for this attribute")
            
            value = VariantAttributeValue(
                attribute_id=attribute_id,
                **value_data.dict()
            )
            db.add(value)
            await db.commit()
            await db.refresh(value)
            
            logger.info(f"Created variant attribute value '{value.value}' for attribute {attribute_id}")
            return value
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating variant attribute value: {e}")
            raise
    
    @staticmethod
    async def create_product_variant(
        db: AsyncSession,
        product_id: int,
        variant_data: ProductVariantCreate
    ) -> ProductVariant:
        """Create a new product variant"""
        try:
            # Get the base product to calculate final price
            product = await db.execute(
                select(Product).where(Product.id == product_id)
            )
            product = product.scalar_one_or_none()
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            # Generate SKU if not provided
            if not variant_data.sku:
                variant_data.sku = await ProductVariantsService.generate_variant_sku(
                    product.sku, variant_data.variant_data
                )
            
            # Calculate final price
            final_price = product.price + variant_data.price_adjustment
            if final_price < 0:
                raise ValueError("Final price cannot be negative")
            
            # Create variant
            variant = ProductVariant(
                product_id=product_id,
                base_price=final_price,
                **variant_data.dict(exclude={'base_price'})
            )
            
            # Set inventory status based on stock quantity
            if variant.stock_quantity > variant.low_stock_threshold:
                variant.inventory_status = InventoryStatus.IN_STOCK
            elif variant.stock_quantity > 0:
                variant.inventory_status = InventoryStatus.LOW_STOCK
            else:
                variant.inventory_status = InventoryStatus.OUT_OF_STOCK
            
            db.add(variant)
            await db.commit()
            await db.refresh(variant)
            
            logger.info(f"Created product variant '{variant.name}' with SKU {variant.sku}")
            return variant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating product variant: {e}")
            raise
    
    @staticmethod
    async def get_product_variants(
        db: AsyncSession,
        product_id: int,
        include_inactive: bool = False
    ) -> List[ProductVariant]:
        """Get all variants for a product"""
        query = select(ProductVariant).where(ProductVariant.product_id == product_id)
        
        if not include_inactive:
            query = query.where(ProductVariant.is_active == True)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_variant_by_id(
        db: AsyncSession,
        variant_id: int
    ) -> Optional[ProductVariant]:
        """Get variant by ID"""
        result = await db.execute(
            select(ProductVariant).where(ProductVariant.id == variant_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_variant_by_sku(
        db: AsyncSession,
        sku: str
    ) -> Optional[ProductVariant]:
        """Get variant by SKU"""
        result = await db.execute(
            select(ProductVariant).where(ProductVariant.sku == sku)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def update_variant(
        db: AsyncSession,
        variant_id: int,
        update_data: ProductVariantUpdate
    ) -> Optional[ProductVariant]:
        """Update a product variant"""
        try:
            variant = await ProductVariantsService.get_variant_by_id(db, variant_id)
            if not variant:
                return None
            
            # Update fields
            update_dict = update_data.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(variant, field, value)
            
            # Recalculate inventory status if stock quantity changed
            if 'stock_quantity' in update_dict:
                if variant.stock_quantity > variant.low_stock_threshold:
                    variant.inventory_status = InventoryStatus.IN_STOCK
                elif variant.stock_quantity > 0:
                    variant.inventory_status = InventoryStatus.LOW_STOCK
                else:
                    variant.inventory_status = InventoryStatus.OUT_OF_STOCK
            
            await db.commit()
            await db.refresh(variant)
            
            logger.info(f"Updated variant {variant_id}")
            return variant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error updating variant {variant_id}: {e}")
            raise
    
    @staticmethod
    async def delete_variant(
        db: AsyncSession,
        variant_id: int
    ) -> bool:
        """Delete a product variant"""
        try:
            variant = await ProductVariantsService.get_variant_by_id(db, variant_id)
            if not variant:
                return False
            
            # Check if variant has been used in orders
            usage_count = await db.execute(
                select(func.count(VariantStockReservation.id)).where(
                    VariantStockReservation.variant_id == variant_id
                )
            )
            if usage_count.scalar() > 0:
                raise ValueError("Cannot delete variant that has been used in orders")
            
            await db.delete(variant)
            await db.commit()
            
            logger.info(f"Deleted variant {variant_id}")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error deleting variant {variant_id}: {e}")
            raise
    
    @staticmethod
    async def search_variants(
        db: AsyncSession,
        filters: VariantSearchFilters,
        skip: int = 0,
        limit: int = 100
    ) -> Tuple[List[ProductVariant], int]:
        """Search variants with filters"""
        query = select(ProductVariant)
        count_query = select(func.count(ProductVariant.id))
        
        # Apply filters
        conditions = []
        if filters.product_id:
            conditions.append(ProductVariant.product_id == filters.product_id)
        if filters.sku:
            conditions.append(ProductVariant.sku.ilike(f"%{filters.sku}%"))
        if filters.name:
            conditions.append(ProductVariant.name.ilike(f"%{filters.name}%"))
        if filters.is_active is not None:
            conditions.append(ProductVariant.is_active == filters.is_active)
        if filters.inventory_status:
            conditions.append(ProductVariant.inventory_status == filters.inventory_status)
        if filters.min_price is not None:
            conditions.append(ProductVariant.base_price >= filters.min_price)
        if filters.max_price is not None:
            conditions.append(ProductVariant.base_price <= filters.max_price)
        if filters.in_stock is not None:
            if filters.in_stock:
                conditions.append(ProductVariant.stock_quantity > 0)
            else:
                conditions.append(ProductVariant.stock_quantity <= 0)
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.execute(count_query)
        total = total.scalar()
        
        # Get paginated results
        query = query.offset(skip).limit(limit).order_by(desc(ProductVariant.created_at))
        result = await db.execute(query)
        variants = result.scalars().all()
        
        return variants, total
    
    @staticmethod
    async def update_variant_inventory(
        db: AsyncSession,
        variant_id: int,
        quantity_change: int,
        transaction_type: str,
        reference_id: Optional[str] = None,
        reference_type: Optional[str] = None,
        notes: Optional[str] = None,
        created_by: Optional[int] = None
    ) -> ProductVariant:
        """Update variant inventory and create history record"""
        try:
            variant = await ProductVariantsService.get_variant_by_id(db, variant_id)
            if not variant:
                raise ValueError(f"Variant {variant_id} not found")
            
            previous_quantity = variant.stock_quantity
            new_quantity = previous_quantity + quantity_change
            
            if new_quantity < 0 and not variant.allow_backorders:
                raise ValueError(f"Insufficient stock for variant {variant_id}")
            
            # Update variant inventory
            variant.stock_quantity = new_quantity
            variant.reserved_quantity = max(0, variant.reserved_quantity)
            
            # Update inventory status
            if new_quantity > variant.low_stock_threshold:
                variant.inventory_status = InventoryStatus.IN_STOCK
            elif new_quantity > 0:
                variant.inventory_status = InventoryStatus.LOW_STOCK
            else:
                variant.inventory_status = InventoryStatus.OUT_OF_STOCK
            
            # Create inventory history record
            history = VariantInventoryHistory(
                variant_id=variant_id,
                transaction_type=transaction_type,
                quantity_change=quantity_change,
                previous_quantity=previous_quantity,
                new_quantity=new_quantity,
                reference_id=reference_id,
                reference_type=reference_type,
                notes=notes,
                created_by=created_by
            )
            db.add(history)
            
            await db.commit()
            await db.refresh(variant)
            
            logger.info(f"Updated inventory for variant {variant_id}: {quantity_change} ({transaction_type})")
            return variant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error updating variant inventory: {e}")
            raise
    
    @staticmethod
    async def get_variant_analytics(
        db: AsyncSession,
        product_id: Optional[int] = None
    ) -> VariantAnalytics:
        """Get variant analytics"""
        try:
            # Base query
            base_query = select(ProductVariant)
            if product_id:
                base_query = base_query.where(ProductVariant.product_id == product_id)
            
            # Total variants
            total_result = await db.execute(select(func.count(ProductVariant.id)).select_from(base_query.subquery()))
            total_variants = total_result.scalar()
            
            # Active variants
            active_result = await db.execute(
                select(func.count(ProductVariant.id)).select_from(
                    base_query.where(ProductVariant.is_active == True).subquery()
                )
            )
            active_variants = active_result.scalar()
            
            # Inventory status counts
            in_stock_result = await db.execute(
                select(func.count(ProductVariant.id)).select_from(
                    base_query.where(ProductVariant.inventory_status == InventoryStatus.IN_STOCK).subquery()
                )
            )
            variants_in_stock = in_stock_result.scalar()
            
            low_stock_result = await db.execute(
                select(func.count(ProductVariant.id)).select_from(
                    base_query.where(ProductVariant.inventory_status == InventoryStatus.LOW_STOCK).subquery()
                )
            )
            variants_low_stock = low_stock_result.scalar()
            
            out_of_stock_result = await db.execute(
                select(func.count(ProductVariant.id)).select_from(
                    base_query.where(ProductVariant.inventory_status == InventoryStatus.OUT_OF_STOCK).subquery()
                )
            )
            variants_out_of_stock = out_of_stock_result.scalar()
            
            # Stock value and average price
            value_result = await db.execute(
                select(
                    func.sum(ProductVariant.base_price * ProductVariant.stock_quantity),
                    func.avg(ProductVariant.base_price)
                ).select_from(base_query.subquery())
            )
            stock_value, avg_price = value_result.first()
            
            # Top selling variants (placeholder - would need order data)
            top_selling_variants = []
            
            return VariantAnalytics(
                total_variants=total_variants or 0,
                active_variants=active_variants or 0,
                variants_in_stock=variants_in_stock or 0,
                variants_low_stock=variants_low_stock or 0,
                variants_out_of_stock=variants_out_of_stock or 0,
                total_stock_value=stock_value or Decimal('0.00'),
                average_price=avg_price or Decimal('0.00'),
                top_selling_variants=top_selling_variants
            )
            
        except Exception as e:
            logger.error(f"Error getting variant analytics: {e}")
            raise
    
    @staticmethod
    async def bulk_create_variants(
        db: AsyncSession,
        product_id: int,
        variants_data: List[ProductVariantCreate]
    ) -> List[ProductVariant]:
        """Bulk create product variants"""
        try:
            created_variants = []
            
            for variant_data in variants_data:
                variant = await ProductVariantsService.create_product_variant(
                    db, product_id, variant_data
                )
                created_variants.append(variant)
            
            logger.info(f"Bulk created {len(created_variants)} variants for product {product_id}")
            return created_variants
            
        except Exception as e:
            logger.error(f"Error in bulk variant creation: {e}")
            raise
