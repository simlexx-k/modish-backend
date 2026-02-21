"""
Tax and KRA compliance service for Modish Mix Store Backend
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import selectinload
from typing import List, Optional, Dict, Tuple
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import json
import uuid

from app.models.tax import (
    TaxRate, TaxCalculation, VATReturn, VATTransaction, 
    TaxCertificate, TaxExemption, TaxType, TaxStatus
)
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.core.logging import get_logger

logger = get_logger(__name__)

class TaxService:
    """Service for managing tax calculations and KRA compliance"""
    
    # Default VAT rate for Kenya (16%)
    DEFAULT_VAT_RATE = Decimal('16.00')
    
    @staticmethod
    async def get_current_tax_rate(
        db: AsyncSession,
        tax_type: TaxType = TaxType.VAT
    ) -> Optional[TaxRate]:
        """
        Get the currently active tax rate for a given tax type
        
        Args:
            db: Database session
            tax_type: Type of tax (default: VAT)
            
        Returns:
            Active TaxRate object or None
        """
        try:
            result = await db.execute(
                select(TaxRate).where(
                    and_(
                        TaxRate.tax_type == tax_type,
                        TaxRate.is_active == True,
                        or_(
                            TaxRate.effective_to.is_(None),
                            TaxRate.effective_to > datetime.utcnow()
                        )
                    )
                ).order_by(TaxRate.effective_from.desc())
            )
            
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting current tax rate for {tax_type}: {e}")
            return None
    
    @staticmethod
    async def calculate_order_tax(
        db: AsyncSession,
        order_id: int,
        user_id: Optional[int] = None
    ) -> Dict[str, any]:
        """
        Calculate tax for an order
        
        Args:
            db: Database session
            order_id: Order ID to calculate tax for
            user_id: User ID for exemption checking
            
        Returns:
            Dict with tax calculation results
        """
        try:
            # Get order with items
            result = await db.execute(
                select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
            )
            order = result.scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            # Get current VAT rate
            vat_rate = await TaxService.get_current_tax_rate(db, TaxType.VAT)
            if not vat_rate:
                # Use default rate if none configured
                vat_rate = TaxRate(
                    id=0,
                    tax_type=TaxType.VAT,
                    rate_percentage=TaxService.DEFAULT_VAT_RATE,
                    effective_from=datetime.utcnow(),
                    description="Default VAT rate"
                )
            
            total_taxable_amount = Decimal('0')
            total_vat_amount = Decimal('0')
            tax_calculations = []
            
            # Calculate tax for each item
            for item in order.items:
                # Check for tax exemptions
                is_exempt = await TaxService._check_tax_exemption(
                    db, item.product_id, user_id, TaxType.VAT
                )
                
                if is_exempt:
                    # Item is tax exempt
                    item_taxable_amount = item.unit_price * item.quantity
                    item_vat_amount = Decimal('0')
                else:
                    # Calculate VAT
                    item_taxable_amount = item.unit_price * item.quantity
                    item_vat_amount = (item_taxable_amount * vat_rate.rate_percentage / 100).quantize(
                        Decimal('0.01'), rounding=ROUND_HALF_UP
                    )
                
                total_taxable_amount += item_taxable_amount
                total_vat_amount += item_vat_amount
                
                # Create tax calculation record
                tax_calc = TaxCalculation(
                    order_id=order_id,
                    tax_type=TaxType.VAT,
                    taxable_amount=item_taxable_amount,
                    tax_amount=item_vat_amount,
                    tax_rate_id=vat_rate.id if vat_rate.id > 0 else None,
                    status=TaxStatus.CALCULATED
                )
                
                tax_calculations.append(tax_calc)
            
            # Save tax calculations
            for tax_calc in tax_calculations:
                db.add(tax_calc)
            
            await db.commit()
            
            logger.info(f"Tax calculated for order {order_id}: VAT {total_vat_amount}")
            
            return {
                "order_id": order_id,
                "total_taxable_amount": float(total_taxable_amount),
                "total_vat_amount": float(total_vat_amount),
                "vat_rate": float(vat_rate.rate_percentage),
                "tax_calculations_count": len(tax_calculations)
            }
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error calculating tax for order {order_id}: {e}")
            raise
    
    @staticmethod
    async def _check_tax_exemption(
        db: AsyncSession,
        product_id: int,
        user_id: Optional[int],
        tax_type: TaxType
    ) -> bool:
        """
        Check if a product/user combination is exempt from tax
        
        Args:
            db: Database session
            product_id: Product ID to check
            user_id: User ID to check
            tax_type: Type of tax to check
            
        Returns:
            True if exempt, False otherwise
        """
        try:
            # Get active exemptions
            result = await db.execute(
                select(TaxExemption).where(
                    and_(
                        TaxExemption.is_active == True,
                        TaxExemption.effective_from <= datetime.utcnow(),
                        or_(
                            TaxExemption.effective_to.is_(None),
                            TaxExemption.effective_to > datetime.utcnow()
                        )
                    )
                )
            )
            
            exemptions = result.scalars().all()
            
            for exemption in exemptions:
                # Check if product is applicable
                if exemption.applicable_products:
                    try:
                        applicable_products = json.loads(exemption.applicable_products)
                        if product_id in applicable_products:
                            return True
                    except json.JSONDecodeError:
                        continue
                
                # Check if user type is applicable
                if exemption.applicable_customers and user_id:
                    try:
                        applicable_customers = json.loads(exemption.applicable_customers)
                        # TODO: Check user type/category
                        pass
                    except json.JSONDecodeError:
                        continue
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking tax exemption: {e}")
            return False
    
    @staticmethod
    async def generate_vat_return(
        db: AsyncSession,
        return_period: str,  # Format: YYYY-MM
        user_id: int
    ) -> Optional[VATReturn]:
        """
        Generate VAT return for a specific period
        
        Args:
            db: Database session
            return_period: Return period in YYYY-MM format
            user_id: User ID generating the return
            
        Returns:
            VATReturn object if successful, None otherwise
        """
        try:
            # Parse period
            year, month = map(int, return_period.split('-'))
            period_start = datetime(year, month, 1)
            if month == 12:
                period_end = datetime(year + 1, 1, 1) - timedelta(days=1)
            else:
                period_end = datetime(year, month + 1, 1) - timedelta(days=1)
            
            # Check if return already exists
            existing_result = await db.execute(
                select(VATReturn).where(VATReturn.return_period == return_period)
            )
            if existing_result.scalar_one_or_none():
                raise ValueError(f"VAT return for period {return_period} already exists")
            
            # Get orders for the period
            orders_result = await db.execute(
                select(Order).where(
                    and_(
                        Order.created_at >= period_start,
                        Order.created_at <= period_end,
                        Order.status.in_(["paid", "fulfilled", "delivered"])
                    )
                )
            )
            orders = orders_result.scalars().all()
            
            # Calculate totals
            total_sales = Decimal('0')
            total_vat_output = Decimal('0')
            total_purchases = Decimal('0')
            total_vat_input = Decimal('0')
            
            vat_transactions = []
            
            for order in orders:
                # Get tax calculations for the order
                tax_result = await db.execute(
                    select(TaxCalculation).where(
                        and_(
                            TaxCalculation.order_id == order.id,
                            TaxCalculation.tax_type == TaxType.VAT
                        )
                    )
                )
                tax_calcs = tax_result.scalars().all()
                
                for tax_calc in tax_calcs:
                    if order.status in ["paid", "fulfilled", "delivered"]:
                        # This is a sale (output VAT)
                        total_sales += tax_calc.taxable_amount
                        total_vat_output += tax_calc.tax_amount
                        
                        # Create VAT transaction record
                        vat_trans = VATTransaction(
                            vat_return_id=None,  # Will be set after VAT return is created
                            order_id=order.id,
                            transaction_type="sale",
                            taxable_amount=tax_calc.taxable_amount,
                            vat_amount=tax_calc.tax_amount,
                            vat_rate=tax_calc.tax_rate.rate_percentage if tax_calc.tax_rate else TaxService.DEFAULT_VAT_RATE,
                            transaction_date=order.created_at
                        )
                        vat_transactions.append(vat_trans)
            
            # Calculate net VAT payable
            net_vat_payable = total_vat_output - total_vat_input
            
            # Create VAT return
            vat_return = VATReturn(
                return_period=return_period,
                filing_deadline=period_end + timedelta(days=20),  # 20th of next month
                total_sales=total_sales,
                total_vat_output=total_vat_output,
                total_purchases=total_purchases,
                total_vat_input=total_vat_input,
                net_vat_payable=net_vat_payable,
                created_by=user_id
            )
            
            db.add(vat_return)
            await db.commit()
            await db.refresh(vat_return)
            
            # Create VAT transactions
            for vat_trans in vat_transactions:
                vat_trans.vat_return_id = vat_return.id
                db.add(vat_trans)
            
            await db.commit()
            
            logger.info(f"VAT return generated for period {return_period}")
            return vat_return
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error generating VAT return for period {return_period}: {e}")
            return None
    
    @staticmethod
    async def file_vat_return(
        db: AsyncSession,
        vat_return_id: int,
        kra_credentials: Dict[str, str]
    ) -> Dict[str, any]:
        """
        File VAT return with KRA
        
        Args:
            db: AsyncSession: Database session
            vat_return_id: VAT return ID to file
            kra_credentials: KRA API credentials
            
        Returns:
            Dict with filing results
        """
        try:
            # Get VAT return
            result = await db.execute(
                select(VATReturn).where(VATReturn.id == vat_return_id)
            )
            vat_return = result.scalar_one_or_none()
            
            if not vat_return:
                raise ValueError(f"VAT return {vat_return_id} not found")
            
            if vat_return.status != "pending":
                raise ValueError(f"VAT return {vat_return_id} is not pending")
            
            # TODO: Implement actual KRA API integration
            # For now, simulate the filing process
            
            # Simulate KRA API call
            kra_reference = f"KRA{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
            kra_response = "VAT return filed successfully"
            
            # Update VAT return
            vat_return.status = "filed"
            vat_return.filed_at = datetime.utcnow()
            vat_return.kra_reference = kra_reference
            vat_return.kra_response = kra_response
            vat_return.kra_filing_date = datetime.utcnow()
            vat_return.updated_at = datetime.utcnow()
            
            await db.commit()
            
            logger.info(f"VAT return {vat_return_id} filed with KRA: {kra_reference}")
            
            return {
                "success": True,
                "vat_return_id": vat_return_id,
                "kra_reference": kra_reference,
                "status": "filed",
                "filed_at": vat_return.filed_at.isoformat()
            }
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error filing VAT return {vat_return_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    async def generate_tax_certificate(
        db: AsyncSession,
        user_id: int,
        certificate_type: str,
        certificate_data: Optional[Dict] = None
    ) -> Optional[TaxCertificate]:
        """
        Generate a tax certificate for a user
        
        Args:
            db: Database session
            user_id: User ID to generate certificate for
            certificate_type: Type of certificate
            certificate_data: Additional certificate data
            
        Returns:
            TaxCertificate object if successful, None otherwise
        """
        try:
            # Generate unique certificate number
            certificate_number = f"TC{datetime.utcnow().strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}"
            
            # Create certificate
            certificate = TaxCertificate(
                user_id=user_id,
                certificate_type=certificate_type,
                certificate_number=certificate_number,
                issue_date=datetime.utcnow(),
                certificate_data=json.dumps(certificate_data) if certificate_data else None
            )
            
            db.add(certificate)
            await db.commit()
            await db.refresh(certificate)
            
            logger.info(f"Tax certificate generated for user {user_id}: {certificate_number}")
            return certificate
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error generating tax certificate for user {user_id}: {e}")
            return None
    
    @staticmethod
    async def get_tax_summary(
        db: AsyncSession,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None
    ) -> Dict[str, any]:
        """
        Get tax summary for a period
        
        Args:
            db: Database session
            period_start: Start of period
            period_end: End of period
            
        Returns:
            Tax summary statistics
        """
        try:
            # Build query conditions
            conditions = []
            if period_start:
                conditions.append(TaxCalculation.calculated_at >= period_start)
            if period_end:
                conditions.append(TaxCalculation.calculated_at <= period_end)
            
            # Get tax calculations
            query = select(TaxCalculation)
            if conditions:
                query = query.where(and_(*conditions))
            
            result = await db.execute(query)
            tax_calcs = result.scalars().all()
            
            # Calculate summary
            total_taxable_amount = sum(calc.taxable_amount for calc in tax_calcs)
            total_tax_amount = sum(calc.tax_amount for calc in tax_calcs)
            total_orders = len(set(calc.order_id for calc in tax_calcs))
            
            # Group by tax type
            tax_by_type = {}
            for calc in tax_calcs:
                tax_type = calc.tax_type.value
                if tax_type not in tax_by_type:
                    tax_by_type[tax_type] = {
                        "taxable_amount": Decimal('0'),
                        "tax_amount": Decimal('0'),
                        "count": 0
                    }
                
                tax_by_type[tax_type]["taxable_amount"] += calc.taxable_amount
                tax_by_type[tax_type]["tax_amount"] += calc.tax_amount
                tax_by_type[tax_type]["count"] += 1
            
            return {
                "period_start": period_start.isoformat() if period_start else None,
                "period_end": period_end.isoformat() if period_end else None,
                "total_taxable_amount": float(total_taxable_amount),
                "total_tax_amount": float(total_tax_amount),
                "total_orders": total_orders,
                "tax_by_type": {
                    tax_type: {
                        "taxable_amount": float(data["taxable_amount"]),
                        "tax_amount": float(data["tax_amount"]),
                        "count": data["count"]
                    }
                    for tax_type, data in tax_by_type.items()
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting tax summary: {e}")
            return {}

# Global instance
tax_service = TaxService()
