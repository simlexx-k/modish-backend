"""
Product management endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, and_, or_, text
from sqlalchemy.orm import selectinload
from typing import List, Optional
from decimal import Decimal

from app.db.database import get_db
from app.models.product import Product, Category
from app.models.order import OrderItem, OrderStatus, Order
from app.models.user import User, UserRole
from app.schemas.product import (
    ProductCreate, ProductUpdate, ProductResponse,
    CategoryCreate, CategoryUpdate, CategoryResponse,
    CategoryBrief, CategoryDetail, ProductListResponse,
)
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# Admin router for admin-only operations
admin_router = APIRouter()

# (moved categories endpoints above to avoid path ambiguity with /{product_id})


async def _get_product_with_category(db: AsyncSession, product_id: int) -> Optional[Product]:
    """Load product with category eagerly for safe async response serialization."""
    result = await db.execute(
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.id == product_id)
    )
    return result.scalar_one_or_none()

@router.get("/", response_model=List[ProductResponse])
async def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    category_id: Optional[int] = None,
    search: Optional[str] = None,
    min_price: Optional[Decimal] = None,
    max_price: Optional[Decimal] = None,
    currency: str = Query("KES", max_length=3),
    sort: str = Query("newest", pattern=r"^(newest|price_asc|price_desc|name)$"),
    brands: Optional[List[str]] = Query(None, description="Filter by one or more brands"),
    is_featured: Optional[bool] = Query(None, description="Filter featured products"),
    db: AsyncSession = Depends(get_db),
    response: Response = None,
):
    """List products with filtering and pagination"""
    try:
        # Base query
        base_filters = [Product.is_active == True]
        
        # Apply filters
        if category_id:
            base_filters.append(Product.category_id == category_id)
        
        if search:
            # Simple text search - in production, use full-text search
            search_term = f"%{search}%"
            base_filters.append(
                or_(
                    Product.name.ilike(search_term),
                    Product.description.ilike(search_term)
                )
            )
        
        if min_price is not None:
            base_filters.append(Product.price >= min_price)
        
        if max_price is not None:
            base_filters.append(Product.price <= max_price)
        
        if currency != "KES":
            base_filters.append(Product.currency == currency)

        if brands:
            base_filters.append(Product.brand.in_(brands))

        if is_featured is not None:
            base_filters.append(Product.is_featured == is_featured)

        # For count
        count_query = select(func.count()).select_from(Product).where(and_(*base_filters))
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        
        # Query with filters
        query = (
            select(Product)
            .options(selectinload(Product.category))
            .where(and_(*base_filters))
        )
        
        # Apply pagination and ordering
        if sort == "price_asc":
            query = query.order_by(Product.price.asc())
        elif sort == "price_desc":
            query = query.order_by(Product.price.desc())
        elif sort == "name":
            query = query.order_by(Product.name.asc())
        else:
            query = query.order_by(Product.created_at.desc())

        query = query.offset(skip).limit(limit)
        
        result = await db.execute(query)
        products = result.scalars().all()

        # Optional: include rating aggregates
        try:
            # Skip aggregation if reviews table doesn't exist to avoid transaction errors
            exists = await db.scalar(text("SELECT to_regclass('public.reviews')"))
            if exists:
                from app.models.review import Review
                ids = [p.id for p in products]
                if ids:
                    rating_query = (
                        select(
                            Review.product_id,
                            func.avg(Review.rating).label("avg_rating"),
                            func.count(Review.id).label("reviews_count"),
                        )
                        .where(and_(Review.product_id.in_(ids), Review.status == "approved"))
                        .group_by(Review.product_id)
                    )
                    rres = await db.execute(rating_query)
                    rating_map = {row.product_id: (float(row.avg_rating), int(row.reviews_count)) for row in rres}
                    for p in products:
                        if p.id in rating_map:
                            avg, cnt = rating_map[p.id]
                            setattr(p, "average_rating", avg)
                            setattr(p, "reviews_count", cnt)
        except Exception as e:
            logger.error(f"Rating aggregation error: {e}")
            await db.rollback()
        
        # Set total count header for pagination
        if response is not None:
            response.headers["X-Total-Count"] = str(total)
        
        return products

    except Exception as e:
        logger.error(f"Product listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve products"
        )

@router.get("/list", response_model=ProductListResponse)
async def list_products_paged(
    skip: int = Query(0, ge=0),
    limit: int = Query(12, ge=1, le=1000),
    category_id: Optional[int] = None,
    search: Optional[str] = None,
    min_price: Optional[Decimal] = None,
    max_price: Optional[Decimal] = None,
    currency: str = Query("KES", max_length=3),
    sort: str = Query("newest", pattern=r"^(newest|price_asc|price_desc|name)$"),
    brands: Optional[List[str]] = Query(None),
    is_featured: Optional[bool] = Query(None, description="Filter featured products"),
    db: AsyncSession = Depends(get_db),
):
    """List products with pagination and metadata"""
    try:
        base_filters = [Product.is_active == True]

        if category_id:
            base_filters.append(Product.category_id == category_id)
        if search:
            search_term = f"%{search}%"
            base_filters.append(or_(Product.name.ilike(search_term), Product.description.ilike(search_term)))
        if min_price is not None:
            base_filters.append(Product.price >= min_price)
        if max_price is not None:
            base_filters.append(Product.price <= max_price)
        if currency != "KES":
            base_filters.append(Product.currency == currency)

        filters_no_brand = list(base_filters)
        if brands:
            base_filters.append(Product.brand.in_(brands))

        if is_featured is not None:
            base_filters.append(Product.is_featured == is_featured)

        # total count
        total_res = await db.execute(select(func.count()).select_from(Product).where(and_(*base_filters)))
        total = int(total_res.scalar() or 0)

        # available brands (from filters without brand)
        brands_res = await db.execute(
            select(Product.brand)
            .where(and_(*filters_no_brand), Product.brand.isnot(None))
            .distinct()
            .order_by(Product.brand.asc())
        )
        available_brands = [row[0] for row in brands_res if row[0]]

        # query items
        query = (
            select(Product)
            .options(selectinload(Product.category))
            .where(and_(*base_filters))
        )
        if sort == "price_asc":
            query = query.order_by(Product.price.asc())
        elif sort == "price_desc":
            query = query.order_by(Product.price.desc())
        elif sort == "name":
            query = query.order_by(Product.name.asc())
        else:
            query = query.order_by(Product.created_at.desc())
        query = query.offset(skip).limit(limit)
        items_res = await db.execute(query)
        items = items_res.scalars().all()

        # rating aggregates
        try:
            exists = await db.scalar(text("SELECT to_regclass('public.reviews')"))
            if exists:
                from app.models.review import Review
                ids = [p.id for p in items]
                if ids:
                    rating_query = (
                        select(
                            Review.product_id,
                            func.avg(Review.rating).label("avg_rating"),
                            func.count(Review.id).label("reviews_count"),
                        )
                        .where(and_(Review.product_id.in_(ids), Review.status == "approved"))
                        .group_by(Review.product_id)
                    )
                    rres = await db.execute(rating_query)
                    rating_map = {row.product_id: (float(row.avg_rating), int(row.reviews_count)) for row in rres}
                    for p in items:
                        if p.id in rating_map:
                            avg, cnt = rating_map[p.id]
                            setattr(p, "average_rating", avg)
                            setattr(p, "reviews_count", cnt)
        except Exception as e:
            logger.error(f"Rating aggregation error: {e}")
            await db.rollback()

        return ProductListResponse(
            items=items,
            total=total,
            skip=skip,
            limit=limit,
            available_brands=available_brands,
        )

    except Exception as e:
        logger.error(f"Product listing (paged) error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve products")

# Place categories routes BEFORE the dynamic /{product_id} route to avoid ambiguity
@router.get("/categories", response_model=List[CategoryBrief])
async def list_categories(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db)
):
    """List product categories"""
    try:
        query = select(Category).where(Category.is_active == True).order_by(Category.sort_order, Category.name)
        query = query.offset(skip).limit(limit)
        
        result = await db.execute(query)
        categories = result.scalars().all()
        
        return categories
        
    except Exception as e:
        logger.error(f"Category listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve categories"
        )

@router.get("/categories/{category_id}", response_model=CategoryBrief)
async def get_category(category_id: int, db: AsyncSession = Depends(get_db)):
    """Get category by ID"""
    try:
        result = await db.execute(
            select(Category).where(Category.id == category_id, Category.is_active == True)
        )
        category = result.scalar_one_or_none()
        
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found"
        )
        
        return category
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Category retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve category"
        )

# (categories endpoints moved above)

@router.get("/by-ids", response_model=List[ProductResponse])
async def get_products_by_ids(
    ids: List[int] = Query(..., description="Product IDs"),
    db: AsyncSession = Depends(get_db),
):
    """Get multiple products by IDs (order preserved)."""
    try:
        if not ids:
            return []
        res = await db.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.id.in_(ids), Product.is_active == True)
        )
        items = res.scalars().all()
        m = {p.id: p for p in items}
        ordered = [m[i] for i in ids if i in m]
        return ordered
    except Exception as e:
        logger.error(f"Get products by ids error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve products")

@router.get("/by-slugs", response_model=List[ProductResponse])
async def get_products_by_slugs(
    slugs: List[str] = Query(..., description="Product slugs"),
    db: AsyncSession = Depends(get_db),
):
    """Get multiple products by slugs (order preserved)."""
    try:
        if not slugs:
            return []
        res = await db.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.slug.in_(slugs), Product.is_active == True)
        )
        items = res.scalars().all()
        m = {p.slug: p for p in items}
        ordered = [m[s] for s in slugs if s in m]
        return ordered
    except Exception as e:
        logger.error(f"Get products by slugs error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve products by slugs")

@router.get("/best-sellers", response_model=ProductListResponse)
async def best_sellers(
    skip: int = Query(0, ge=0),
    limit: int = Query(8, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Best sellers by lifetime quantity (paid/fulfilled orders). Fallback to newest if query fails."""
    from sqlalchemy import desc
    try:
        qty_sum = func.coalesce(func.sum(OrderItem.quantity), 0).label("qty")
        base = (
            select(Product, qty_sum)
            .join(OrderItem, OrderItem.product_id == Product.id, isouter=True)
            .join(Order, Order.id == OrderItem.order_id, isouter=True)
            .where(Product.is_active == True)
            .where(
                or_(
                    Order.id.is_(None),
                    Order.status.in_([OrderStatus.PAID.value, OrderStatus.FULFILLED.value])
                )
            )
            .group_by(Product.id)
            .order_by(desc("qty"), Product.created_at.desc())
        )
        total_res = await db.execute(select(func.count()).select_from(Product).where(Product.is_active == True))
        total = int(total_res.scalar() or 0)
        res = await db.execute(base.offset(skip).limit(limit))
        rows = res.all()
        items = [row[0] for row in rows]
        if items:
            ids_only = [p.id for p in items]
            cres = await db.execute(select(Product).options(selectinload(Product.category)).where(Product.id.in_(ids_only)))
            loaded = {p.id: p for p in cres.scalars().all()}
            items = [loaded.get(i, it) for i, it in zip(ids_only, items)]
        return ProductListResponse(items=items, total=total, skip=skip, limit=limit)
    except Exception as e:
        logger.error(f"Best sellers error: {e}")
        # Ensure transaction is clean before fallback
        try:
            await db.rollback()
        except Exception:
            pass
        # Fallback to newest products if aggregation fails
        try:
            fallback = (
                select(Product)
                .where(Product.is_active == True)
                .order_by(Product.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            fres = await db.execute(fallback)
            items = fres.scalars().all()
            total_res = await db.execute(select(func.count()).select_from(Product).where(Product.is_active == True))
            total = int(total_res.scalar() or 0)
            return ProductListResponse(items=items, total=total, skip=skip, limit=limit)
        except Exception as e2:
            logger.error(f"Best sellers fallback error: {e2}")
            # Last-resort fallback to empty list to avoid 500s in storefront
            return ProductListResponse(items=[], total=0, skip=skip, limit=limit)

@router.get("/trending", response_model=ProductListResponse)
async def trending_products(
    days: int = Query(90, ge=1, le=365),
    skip: int = Query(0, ge=0),
    limit: int = Query(8, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Return trending products using order data (top by quantity in last N days). Fallback to newest if query fails or no data."""
    try:
        from sqlalchemy import desc
        # Compute lookback timestamp using Postgres interval
        lookback = func.now() - func.make_interval(0, 0, 0, days)

        qty_sum = func.coalesce(func.sum(OrderItem.quantity), 0).label("qty")
        base = (
            select(Product, qty_sum)
            .join(OrderItem, OrderItem.product_id == Product.id, isouter=True)
            .join(Order, Order.id == OrderItem.order_id, isouter=True)
            .where(Product.is_active == True)
            .where(or_(Order.id.is_(None), Order.created_at >= lookback))
            .where(
                or_(
                    Order.id.is_(None),
                    Order.status.in_([OrderStatus.PAID.value, OrderStatus.FULFILLED.value])
                )
            )
            .group_by(Product.id)
            .order_by(desc("qty"), Product.created_at.desc())
        )
        total_res = await db.execute(select(func.count()).select_from(Product).where(Product.is_active == True))
        total = int(total_res.scalar() or 0)

        q = base.offset(skip).limit(limit)
        res = await db.execute(q)
        rows = res.all()
        items = [row[0] for row in rows]

        if not items:
            fallback = (
                select(Product)
                .where(Product.is_active == True)
                .order_by(Product.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            fres = await db.execute(fallback)
            items = fres.scalars().all()

        # eager load categories
        ids = [p.id for p in items]
        if ids:
            cres = await db.execute(select(Product).options(selectinload(Product.category)).where(Product.id.in_(ids)))
            loaded = {p.id: p for p in cres.scalars().all()}
            items = [loaded.get(i, it) for i, it in zip(ids, items)]

        return ProductListResponse(items=items, total=total, skip=skip, limit=limit)
    except Exception as e:
        logger.error(f"Trending products error: {e}")
        # Rollback before running fallback query
        try:
            await db.rollback()
        except Exception:
            pass
        # Fallback to newest products on any error
        try:
            fallback = (
                select(Product)
                .where(Product.is_active == True)
                .order_by(Product.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            fres = await db.execute(fallback)
            items = fres.scalars().all()
            total_res = await db.execute(select(func.count()).select_from(Product).where(Product.is_active == True))
            total = int(total_res.scalar() or 0)
            return ProductListResponse(items=items, total=total, skip=skip, limit=limit)
        except Exception as e2:
            logger.error(f"Trending fallback error: {e2}")
            # Last-resort fallback to empty list to avoid 500s in storefront
            return ProductListResponse(items=[], total=0, skip=skip, limit=limit)

@router.get("/categories/slug/{slug}", response_model=CategoryDetail)
async def get_category_by_slug(slug: str, db: AsyncSession = Depends(get_db)):
    """Get category by slug with description for page headers"""
    try:
        result = await db.execute(
            select(Category).where(Category.slug == slug, Category.is_active == True)
        )
        category = result.scalar_one_or_none()
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        return category
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Category by slug retrieval error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve category")

@router.get("/slug/{slug}", response_model=ProductResponse)
async def get_product_by_slug(slug: str, db: AsyncSession = Depends(get_db)):
    """Get product by slug"""
    try:
        result = await db.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.slug == slug, Product.is_active == True)
        )
        product = result.scalar_one_or_none()
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        return product
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Product by slug retrieval error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve product")

@router.get("/{product_id}")
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """Legacy product-by-ID endpoint. Redirect permanently to slug-based endpoint."""
    try:
        result = await db.execute(
            select(Product.slug)
            .where(Product.id == product_id, Product.is_active == True)
        )
        slug = result.scalar_one_or_none()
        if not slug:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        return RedirectResponse(url=f"/api/v1/products/slug/{slug}", status_code=status.HTTP_301_MOVED_PERMANENTLY)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Product redirect error: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve product")

# Admin endpoints
@admin_router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new product (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Validate category exists
        if product_data.category_id:
            result = await db.execute(
                select(Category).where(Category.id == product_data.category_id)
            )
            category = result.scalar_one_or_none()
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Category not found"
                )
        
        # Create product
        new_product = Product(
            **product_data.dict(),
            currency=product_data.currency or "KES"  # Default to KES
        )
        
        db.add(new_product)
        await db.commit()
        await db.refresh(new_product)

        loaded_product = await _get_product_with_category(db, new_product.id)
        if not loaded_product:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to load created product"
            )
        
        logger.info(f"New product created by {current_user.email}: {loaded_product.name}")
        return loaded_product
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Product creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Product creation failed"
        )

@admin_router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    product_update: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update a product (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Get product
        product = await _get_product_with_category(db, product_id)
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )
        
        # Update product
        update_data = product_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(Product)
                .where(Product.id == product_id)
                .values(**update_data)
            )
            await db.commit()

        loaded_product = await _get_product_with_category(db, product_id)
        if not loaded_product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )

        logger.info(f"Product updated by {current_user.email}: {loaded_product.name}")

        return loaded_product
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Product update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Product update failed"
        )

@admin_router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    category_data: CategoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new category (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Validate parent category exists
        if category_data.parent_id:
            result = await db.execute(
                select(Category).where(Category.id == category_data.parent_id)
            )
            parent_category = result.scalar_one_or_none()
            if not parent_category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Parent category not found"
                )
        
        # Create category
        new_category = Category(**category_data.dict())
        
        db.add(new_category)
        await db.commit()
        await db.refresh(new_category)
        
        logger.info(f"New category created by {current_user.email}: {new_category.name}")
        return new_category
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Category creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Category creation failed"
        )
