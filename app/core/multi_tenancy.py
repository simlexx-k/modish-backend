"""
Multi-Tenancy Core Service for Modish Mix Store Backend
Manages tenant operations, data isolation, and configuration
"""

import uuid
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.orm import selectinload

from app.models.tenant import Tenant, TenantConfiguration, TenantUser, TenantStatus, TenantPlan
from app.models.user import User
from app.schemas.tenant import (
    TenantCreate, TenantUpdate, TenantConfigurationCreate, TenantConfigurationUpdate,
    TenantUserCreate, TenantUserUpdate, TenantStatusUpdate, TenantPlanUpdate
)
from app.core.errors import ModishMixException
from app.core.config import settings

logger = logging.getLogger(__name__)


class MultiTenancyService:
    """Core service for managing multi-tenancy operations"""
    
    def __init__(self):
        self.default_features = {
            'basic': {
                'max_users': 5,
                'max_products': 1000,
                'max_orders_per_month': 1000,
                'features_enabled': {
                    'analytics': True,
                    'advanced_search': False,
                    'bulk_operations': False,
                    'api_access': False,
                    'custom_domain': False
                }
            },
            'professional': {
                'max_users': 20,
                'max_products': 10000,
                'max_orders_per_month': 10000,
                'features_enabled': {
                    'analytics': True,
                    'advanced_search': True,
                    'bulk_operations': True,
                    'api_access': True,
                    'custom_domain': False
                }
            },
            'enterprise': {
                'max_users': 100,
                'max_products': 100000,
                'max_orders_per_month': 100000,
                'features_enabled': {
                    'analytics': True,
                    'advanced_search': True,
                    'bulk_operations': True,
                    'api_access': True,
                    'custom_domain': True,
                    'white_label': True,
                    'priority_support': True
                }
            }
        }
    
    async def create_tenant(self, db, tenant_data: TenantCreate) -> Tenant:
        """Create a new tenant/store instance"""
        try:
            # Generate unique tenant ID
            tenant_id = f"tenant_{uuid.uuid4().hex[:8]}"
            
            # Get plan limits
            plan_limits = self.default_features.get(tenant_data.plan.value, self.default_features['basic'])
            
            # Create tenant
            tenant = Tenant(
                tenant_id=tenant_id,
                name=tenant_data.name,
                slug=tenant_data.slug,
                description=tenant_data.description,
                contact_email=tenant_data.contact_email,
                contact_phone=tenant_data.contact_phone,
                website_url=tenant_data.website_url,
                business_name=tenant_data.business_name,
                business_registration_number=tenant_data.business_registration_number,
                tax_pin=tenant_data.tax_pin,
                vat_number=tenant_data.vat_number,
                country=tenant_data.country,
                county=tenant_data.county,
                city=tenant_data.city,
                address=tenant_data.address,
                postal_code=tenant_data.postal_code,
                default_currency=tenant_data.default_currency,
                default_language=tenant_data.default_language,
                timezone=tenant_data.timezone,
                plan=tenant_data.plan,
                billing_cycle=tenant_data.billing_cycle,
                features_enabled=tenant_data.features_enabled,
                custom_settings=tenant_data.custom_settings,
                max_users=plan_limits['max_users'],
                max_products=plan_limits['max_products'],
                max_orders_per_month=plan_limits['max_orders_per_month'],
                status=TenantStatus.PENDING_ACTIVATION
            )
            
            db.add(tenant)
            await db.flush()  # Get the tenant ID
            
            # Create default configuration
            config = TenantConfiguration(
                tenant_id=tenant.id,
                accepted_payment_methods=['mpesa', 'stripe'],
                delivery_zones=[{'county': tenant_data.county, 'delivery_fee': 500.0}],
                business_hours={
                    'monday': {'open': '09:00', 'close': '18:00'},
                    'tuesday': {'open': '09:00', 'close': '18:00'},
                    'wednesday': {'open': '09:00', 'close': '18:00'},
                    'thursday': {'open': '09:00', 'close': '18:00'},
                    'friday': {'open': '09:00', 'close': '18:00'},
                    'saturday': {'open': '09:00', 'close': '17:00'},
                    'sunday': {'open': '10:00', 'close': '16:00'}
                }
            )
            
            db.add(config)
            
            # Create tenant owner relationship
            tenant_user = TenantUser(
                tenant_id=tenant.id,
                user_id=tenant_data.owner_user_id,
                role='owner',
                is_active=True,
                is_verified=True,
                can_access_admin=True,
                can_manage_products=True,
                can_manage_orders=True,
                can_manage_users=True,
                can_view_analytics=True
            )
            
            db.add(tenant_user)
            await db.commit()
            
            logger.info(f"Created new tenant: {tenant.tenant_id} ({tenant.name})")
            return tenant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create tenant: {e}")
            raise ModishMixException(f"Failed to create tenant: {str(e)}")
    
    async def get_tenant_by_id(self, db: AsyncSession, tenant_id: int) -> Optional[Tenant]:
        """Get tenant by ID"""
        try:
            result = await db.execute(
                select(Tenant)
                .options(selectinload(Tenant.configurations))
                .where(Tenant.id == tenant_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get tenant by ID {tenant_id}: {e}")
            return None
    
    async def get_tenant_by_slug(self, db: AsyncSession, slug: str) -> Optional[Tenant]:
        """Get tenant by slug"""
        try:
            result = await db.execute(
                select(Tenant)
                .options(selectinload(Tenant.configurations))
                .where(Tenant.slug == slug)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get tenant by slug {slug}: {e}")
            return None
    
    async def get_tenant_by_tenant_id(self, db: AsyncSession, tenant_id: str) -> Optional[Tenant]:
        """Get tenant by tenant_id (unique identifier)"""
        try:
            result = await db.execute(
                select(Tenant)
                .options(selectinload(Tenant.configurations))
                .where(Tenant.tenant_id == tenant_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get tenant by tenant_id {tenant_id}: {e}")
            return None
    
    async def list_tenants(
        self, 
        db: AsyncSession, 
        skip: int = 0, 
        limit: int = 100,
        status: Optional[TenantStatus] = None,
        plan: Optional[TenantPlan] = None,
        country: Optional[str] = None,
        county: Optional[str] = None
    ) -> tuple[List[Tenant], int]:
        """List tenants with filtering and pagination"""
        try:
            # Build query
            query = select(Tenant)
            count_query = select(func.count(Tenant.id))
            
            # Apply filters
            filters = []
            if status:
                filters.append(Tenant.status == status)
            if plan:
                filters.append(Tenant.plan == plan)
            if country:
                filters.append(Tenant.country == country)
            if county:
                filters.append(Tenant.county == county)
            
            if filters:
                query = query.where(and_(*filters))
                count_query = count_query.where(and_(*filters))
            
            # Get total count
            count_result = await db.execute(count_query)
            total = count_result.scalar()
            
            # Get paginated results
            query = query.offset(skip).limit(limit).order_by(Tenant.created_at.desc())
            result = await db.execute(query)
            tenants = result.scalars().all()
            
            return tenants, total
            
        except Exception as e:
            logger.error(f"Failed to list tenants: {e}")
            return [], 0
    
    async def update_tenant(self, db: AsyncSession, tenant_id: int, update_data: TenantUpdate) -> Optional[Tenant]:
        """Update tenant information"""
        try:
            # Get existing tenant
            tenant = await self.get_tenant_by_id(db, tenant_id)
            if not tenant:
                raise ModishMixException(f"Tenant with ID {tenant_id} not found")
            
            # Update fields
            update_dict = update_data.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(tenant, field, value)
            
            tenant.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Updated tenant: {tenant.tenant_id}")
            return tenant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update tenant {tenant_id}: {e}")
            raise ModishMixException(f"Failed to update tenant: {str(e)}")
    
    async def update_tenant_status(self, db, tenant_id: int, status_update: TenantStatusUpdate) -> Optional[Tenant]:
        """Update tenant status"""
        try:
            tenant = await self.get_tenant_by_id(db, tenant_id)
            if not tenant:
                raise ModishMixException(f"Tenant with ID {tenant_id} not found")
            
            old_status = tenant.status
            tenant.status = status_update.status
            
            # Update timestamps based on status
            if status_update.status == TenantStatus.ACTIVE:
                tenant.activated_at = datetime.utcnow()
                tenant.suspended_at = None
            elif status_update.status == TenantStatus.SUSPENDED:
                tenant.suspended_at = datetime.utcnow()
                tenant.activated_at = None
            
            tenant.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Updated tenant {tenant.tenant_id} status from {old_status} to {status_update.status}")
            return tenant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update tenant status {tenant_id}: {e}")
            raise ModishMixException(f"Failed to update tenant status: {str(e)}")
    
    async def update_tenant_plan(self, db: AsyncSession, tenant_id: int, plan_update: TenantPlanUpdate) -> Optional[Tenant]:
        """Update tenant subscription plan"""
        try:
            tenant = await self.get_tenant_by_id(db, tenant_id)
            if not tenant:
                raise ModishMixException(f"Tenant with ID {tenant_id} not found")
            
            # Get new plan limits
            plan_limits = self.default_features.get(plan_update.plan.value, self.default_features['basic'])
            
            # Update plan and limits
            tenant.plan = plan_update.plan
            if plan_update.billing_cycle:
                tenant.billing_cycle = plan_update.billing_cycle
            
            # Update limits based on new plan
            tenant.max_users = plan_limits['max_users']
            tenant.max_products = plan_limits['max_products']
            tenant.max_orders_per_month = plan_limits['max_orders_per_month']
            
            # Update features
            tenant.features_enabled = plan_limits['features_enabled']
            
            # Update subscription dates
            tenant.subscription_start_date = datetime.utcnow()
            if tenant.billing_cycle == 'monthly':
                tenant.subscription_end_date = datetime.utcnow() + timedelta(days=30)
            elif tenant.billing_cycle == 'quarterly':
                tenant.subscription_end_date = datetime.utcnow() + timedelta(days=90)
            elif tenant.billing_cycle == 'yearly':
                tenant.subscription_end_date = datetime.utcnow() + timedelta(days=365)
            
            tenant.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Updated tenant {tenant.tenant_id} plan to {plan_update.plan}")
            return tenant
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update tenant plan {tenant_id}: {e}")
            raise ModishMixException(f"Failed to update tenant plan: {str(e)}")
    
    async def delete_tenant(self, db: AsyncSession, tenant_id: int) -> bool:
        """Delete tenant (soft delete by setting status to inactive)"""
        try:
            tenant = await self.get_tenant_by_id(db, tenant_id)
            if not tenant:
                raise ModishMixException(f"Tenant with ID {tenant_id} not found")
            
            # Soft delete - set status to inactive
            tenant.status = TenantStatus.INACTIVE
            tenant.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Deleted tenant: {tenant.tenant_id}")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to delete tenant {tenant_id}: {e}")
            raise ModishMixException(f"Failed to delete tenant: {str(e)}")
    
    async def get_tenant_configuration(self, db: AsyncSession, tenant_id: int) -> Optional[TenantConfiguration]:
        """Get tenant configuration"""
        try:
            result = await db.execute(
                select(TenantConfiguration)
                .where(TenantConfiguration.tenant_id == tenant_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get tenant configuration for {tenant_id}: {e}")
            return None
    
    async def update_tenant_configuration(
        self, 
        db: AsyncSession, 
        tenant_id: int, 
        config_update: TenantConfigurationUpdate
    ) -> Optional[TenantConfiguration]:
        """Update tenant configuration"""
        try:
            config = await self.get_tenant_configuration(db, tenant_id)
            if not config:
                raise ModishMixException(f"Tenant configuration for {tenant_id} not found")
            
            # Update fields
            update_dict = config_update.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(config, field, value)
            
            config.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Updated tenant configuration for {tenant_id}")
            return config
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update tenant configuration {tenant_id}: {e}")
            raise ModishMixException(f"Failed to update tenant configuration: {str(e)}")
    
    async def get_tenant_users(self, db: AsyncSession, tenant_id: int) -> List[TenantUser]:
        """Get all users for a specific tenant"""
        try:
            result = await db.execute(
                select(TenantUser)
                .options(selectinload(TenantUser.user))
                .where(TenantUser.tenant_id == tenant_id)
                .order_by(TenantUser.created_at.desc())
            )
            return result.scalars().all()
        except Exception as e:
            logger.error(f"Failed to get tenant users for {tenant_id}: {e}")
            return []
    
    async def add_user_to_tenant(self, db: AsyncSession, tenant_user_data: TenantUserCreate) -> TenantUser:
        """Add user to tenant"""
        try:
            # Check if user already exists in tenant
            existing = await db.execute(
                select(TenantUser)
                .where(
                    and_(
                        TenantUser.tenant_id == tenant_user_data.tenant_id,
                        TenantUser.user_id == tenant_user_data.user_id
                    )
                )
            )
            
            if existing.scalar_one_or_none():
                raise ModishMixException("User already exists in this tenant")
            
            # Create tenant user relationship
            tenant_user = TenantUser(
                tenant_id=tenant_user_data.tenant_id,
                user_id=tenant_user_data.user_id,
                role=tenant_user_data.role,
                permissions=tenant_user_data.permissions,
                can_access_admin=tenant_user_data.can_access_admin,
                can_manage_products=tenant_user_data.can_manage_products,
                can_manage_orders=tenant_user_data.can_manage_orders,
                can_manage_users=tenant_user_data.can_manage_users,
                can_view_analytics=tenant_user_data.can_view_analytics
            )
            
            db.add(tenant_user)
            await db.commit()
            
            logger.info(f"Added user {tenant_user_data.user_id} to tenant {tenant_user_data.tenant_id}")
            return tenant_user
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to add user to tenant: {e}")
            raise ModishMixException(f"Failed to add user to tenant: {str(e)}")
    
    async def update_tenant_user(
        self, 
        db: AsyncSession, 
        tenant_id: int, 
        user_id: int, 
        update_data: TenantUserUpdate
    ) -> Optional[TenantUser]:
        """Update tenant user relationship"""
        try:
            result = await db.execute(
                select(TenantUser)
                .where(
                    and_(
                        TenantUser.tenant_id == tenant_id,
                        TenantUser.user_id == user_id
                    )
                )
            )
            
            tenant_user = result.scalar_one_or_none()
            if not tenant_user:
                raise ModishMixException("Tenant user relationship not found")
            
            # Update fields
            update_dict = update_data.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(tenant_user, field, value)
            
            tenant_user.updated_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"Updated tenant user {user_id} in tenant {tenant_id}")
            return tenant_user
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update tenant user: {e}")
            raise ModishMixException(f"Failed to update tenant user: {str(e)}")
    
    async def remove_user_from_tenant(self, db: AsyncSession, tenant_id: int, user_id: int) -> bool:
        """Remove user from tenant"""
        try:
            result = await db.execute(
                select(TenantUser)
                .where(
                    and_(
                        TenantUser.tenant_id == tenant_id,
                        TenantUser.user_id == user_id
                    )
                )
            )
            
            tenant_user = result.scalar_one_or_none()
            if not tenant_user:
                raise ModishMixException("Tenant user relationship not found")
            
            # Check if this is the owner (prevent owner removal)
            if tenant_user.role == 'owner':
                raise ModishMixException("Cannot remove tenant owner")
            
            await db.delete(tenant_user)
            await db.commit()
            
            logger.info(f"Removed user {user_id} from tenant {tenant_id}")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to remove user from tenant: {e}")
            raise ModishMixException(f"Failed to remove user from tenant: {str(e)}")
    
    async def get_tenant_statistics(self, db: AsyncSession) -> Dict[str, Any]:
        """Get overall tenant statistics"""
        try:
            # Get tenant counts by status
            status_counts = await db.execute(
                select(Tenant.status, func.count(Tenant.id))
                .group_by(Tenant.status)
            )
            status_stats = dict(status_counts.all())
            
            # Get tenant counts by plan
            plan_counts = await db.execute(
                select(Tenant.plan, func.count(Tenant.id))
                .group_by(Tenant.plan)
            )
            plan_stats = dict(plan_counts.all())
            
            # Get tenant counts by county
            county_counts = await db.execute(
                select(Tenant.county, func.count(Tenant.id))
                .where(Tenant.county.isnot(None))
                .group_by(Tenant.county)
            )
            county_stats = dict(county_counts.all())
            
            # Get total counts
            total_tenants = await db.execute(select(func.count(Tenant.id)))
            total_tenants = total_tenants.scalar()
            
            total_users = await db.execute(select(func.count(TenantUser.id)))
            total_users = total_users.scalar()
            
            return {
                'total_tenants': total_tenants,
                'status_distribution': status_stats,
                'plan_distribution': plan_stats,
                'county_distribution': county_stats,
                'total_users': total_users
            }
            
        except Exception as e:
            logger.error(f"Failed to get tenant statistics: {e}")
            return {}
    
    async def check_tenant_limits(self, db: AsyncSession, tenant_id: int) -> Dict[str, Any]:
        """Check if tenant has reached their plan limits"""
        try:
            tenant = await self.get_tenant_by_id(db, tenant_id)
            if not tenant:
                return {}
            
            # Get current usage
            user_count = await db.execute(
                select(func.count(TenantUser.id))
                .where(TenantUser.tenant_id == tenant_id)
            )
            user_count = user_count.scalar()
            
            # Get product count (assuming products table has tenant_id)
            # This would need to be implemented based on your product model structure
            product_count = 0  # Placeholder
            
            # Get monthly order count
            current_month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            order_count = await db.execute(
                select(func.count(1))
                .select_from(TenantUser)
                .join(User, TenantUser.user_id == User.id)
                # This would need to be adjusted based on your order model structure
            )
            order_count = order_count.scalar()
            
            return {
                'tenant_id': tenant.tenant_id,
                'plan': tenant.plan.value,
                'limits': {
                    'max_users': tenant.max_users,
                    'max_products': tenant.max_products,
                    'max_orders_per_month': tenant.max_orders_per_month
                },
                'current_usage': {
                    'users': user_count,
                    'products': product_count,
                    'orders_this_month': order_count
                },
                'warnings': {
                    'users_near_limit': user_count >= (tenant.max_users * 0.8),
                    'products_near_limit': product_count >= (tenant.max_products * 0.8),
                    'orders_near_limit': order_count >= (tenant.max_orders_per_month * 0.8)
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to check tenant limits for {tenant_id}: {e}")
            return {}
    
    async def ensure_unified_tenant_exists(self, db) -> Tenant:
        """Ensure the unified tenant exists for unified mode"""
        try:
            # Check if unified tenant already exists by slug (since slug should be unique)
            unified_tenant = await db.execute(
                select(Tenant).where(Tenant.slug == settings.DEFAULT_TENANT_SLUG)
            )
            unified_tenant = unified_tenant.scalar_one_or_none()
            
            if unified_tenant:
                logger.info(f"Unified tenant already exists: {unified_tenant.tenant_id}")
                return unified_tenant
            
            # Create unified tenant if it doesn't exist
            logger.info("Creating unified tenant for unified mode")
            
            # First, create a default admin user for the unified tenant
            from app.models.user import User, UserRole
            from app.core.security import get_password_hash
            
            # Check if default admin user exists
            default_admin = await db.execute(
                select(User).where(User.email == "admin@modishmix.com")
            )
            default_admin = default_admin.scalar_one_or_none()
            
            if not default_admin:
                # Create default admin user
                default_admin = User(
                    email="admin@modishmix.com",
                    hashed_password=get_password_hash("admin123"),  # Change this in production
                    role="admin",
                    first_name="System",
                    last_name="Administrator",
                    is_active=True,
                    is_verified=True
                )
                db.add(default_admin)
                await db.flush()  # Get the user ID
                logger.info(f"Created default admin user: {default_admin.id}")
            else:
                logger.info(f"Using existing admin user: {default_admin.id}")
            
            unified_tenant_data = TenantCreate(
                name=settings.DEFAULT_TENANT_NAME,
                slug=settings.DEFAULT_TENANT_SLUG,
                description="Unified Modish Mix Store - Single tenant mode",
                contact_email="admin@modishmix.com",
                business_name=settings.DEFAULT_TENANT_NAME,
                plan=TenantPlan.ENTERPRISE,  # Give all features
                country="KE",
                default_currency="KES",
                default_language="EN",
                timezone="Africa/Nairobi",
                owner_user_id=default_admin.id  # Use the default admin user
            )
            
            unified_tenant = await self.create_tenant(db, unified_tenant_data)
            
            # Set the tenant status directly instead of calling update_tenant_status
            # This avoids the async context issue
            unified_tenant.status = TenantStatus.ACTIVE
            unified_tenant.activated_at = datetime.utcnow()
            unified_tenant.updated_at = datetime.utcnow()
            
            # Commit the changes
            await db.commit()
            
            logger.info(f"Created and activated unified tenant: {unified_tenant.tenant_id}")
            return unified_tenant
            
        except Exception as e:
            logger.error(f"Failed to ensure unified tenant exists: {e}")
            raise ModishMixException(f"Failed to initialize unified tenant: {e}")

    async def get_current_tenant_context(self, db: AsyncSession, tenant_id: str = None) -> Optional[Tenant]:
        """Get current tenant context based on configuration"""
        if not settings.MULTI_TENANCY_ENABLED:
            # In unified mode, always return the unified tenant
            return await self.get_tenant_by_tenant_id(db, settings.DEFAULT_TENANT_ID)
        
        # In multi-tenant mode, use the provided tenant_id
        if tenant_id:
            return await self.get_tenant_by_tenant_id(db, tenant_id)
        
        return None

    async def is_multi_tenancy_enabled(self) -> bool:
        """Check if multi-tenancy is enabled"""
        return settings.MULTI_TENANCY_ENABLED

    async def get_unified_tenant(self, db: AsyncSession) -> Optional[Tenant]:
        """Get the unified tenant (always available in unified mode)"""
        return await self.get_tenant_by_tenant_id(db, settings.DEFAULT_TENANT_ID)


# Global instance
multi_tenancy_service = MultiTenancyService()
