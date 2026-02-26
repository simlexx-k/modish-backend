"""
Search endpoints for Modish Mix Store Backend
"""

import time
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from decimal import Decimal

from app.db.database import get_db
from app.models.product import Product, Category
from app.models.user import User
from app.schemas.search import (
    SearchRequest, SearchResponse, SearchResult, SearchAggregation,
    SearchSuggestion, ReindexRequest, ReindexResponse, SearchHealthCheck
)
from app.services.search_service import search_service
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# Helper functions
async def get_product_with_category(product_id: int, db: AsyncSession) -> tuple[Product, Optional[Category]]:
    """Get product with its category"""
    result = await db.execute(
        select(Product, Category).outerjoin(Category, Product.category_id == Category.id)
        .where(Product.id == product_id)
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Product not found")
    return row[0], row[1]

async def get_all_products_with_categories(db: AsyncSession) -> List[tuple[Product, Optional[Category]]]:
    """Get all active products with their categories"""
    result = await db.execute(
        select(Product, Category).outerjoin(Category, Product.category_id == Category.id)
        .where(Product.is_active == True, Product.status == "active")
    )
    return result.all()

# Public endpoints
@router.post("/products/search", response_model=SearchResponse)
async def search_products(
    search_request: SearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """Search products with advanced filtering and sorting"""
    start_time = time.time()
    
    try:
        # Convert filters to dict format expected by search service
        filters = None
        if search_request.filters:
            filters = {}
            if search_request.filters.category_id:
                filters["category_id"] = search_request.filters.category_id
            if search_request.filters.brand:
                filters["brand"] = search_request.filters.brand
            if search_request.filters.min_price:
                filters["min_price"] = float(search_request.filters.min_price)
            if search_request.filters.max_price:
                filters["max_price"] = float(search_request.filters.max_price)
            if search_request.filters.currency:
                filters["currency"] = search_request.filters.currency
        
        # Execute search
        results, total = await search_service.search_products(
            query=search_request.query,
            filters=filters,
            sort_by=search_request.sort_by.value,
            page=search_request.page,
            page_size=search_request.page_size,
            language=search_request.language
        )
        
        # Convert results to SearchResult schema
        search_results = []
        for result in results:
            search_result = SearchResult(
                id=result["id"],
                sku=result["sku"],
                slug=result.get("slug"),
                name=result["name"],
                description=result["description"],
                price=Decimal(str(result["price"])),
                currency=result["currency"],
                category_id=result["category_id"],
                category_name=result["category_name"],
                category_slug=result["category_slug"],
                brand=result["brand"],
                status=result["status"],
                is_active=result["is_active"],
                rating=result["rating"],
                review_count=result["review_count"],
                created_at=result["created_at"],
                updated_at=result["updated_at"],
                score=result["score"],
                highlights=result.get("highlights")
            )
            search_results.append(search_result)
        
        # Calculate total pages
        total_pages = (total + search_request.page_size - 1) // search_request.page_size
        
        # Get aggregations from search results (simplified for now)
        aggregations = SearchAggregation(
            categories=[],  # TODO: Extract from search response
            brands=[],      # TODO: Extract from search response
            price_ranges=[] # TODO: Extract from search response
        )
        
        # Get search suggestions
        suggestions = await search_service.suggest_products(search_request.query, 5)
        search_suggestions = [
            SearchSuggestion(text=suggestion, score=1.0) 
            for suggestion in suggestions
        ]
        
        execution_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        logger.info(f"Search completed: '{search_request.query}' returned {total} results in {execution_time:.2f}ms")
        
        return SearchResponse(
            results=search_results,
            total=total,
            page=search_request.page,
            page_size=search_request.page_size,
            total_pages=total_pages,
            query=search_request.query,
            filters_applied=search_request.filters,
            sort_by=search_request.sort_by,
            aggregations=aggregations,
            suggestions=search_suggestions,
            execution_time_ms=execution_time
        )
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred during search. Please try again."
        )

@router.get("/products/search/suggest", response_model=List[SearchSuggestion])
async def get_search_suggestions(
    query: str = Query(..., min_length=1, max_length=100),
    size: int = Query(5, ge=1, le=20)
):
    """Get search suggestions for autocomplete"""
    try:
        suggestions = await search_service.suggest_products(query, size)
        return [
            SearchSuggestion(text=suggestion, score=1.0) 
            for suggestion in suggestions
        ]
    except Exception as e:
        logger.error(f"Error getting suggestions: {e}")
        return []

@router.get("/products/search/health", response_model=SearchHealthCheck)
async def search_health_check():
    """Check search service health"""
    try:
        # Check Elasticsearch connection
        es_connected = await search_service.es.ping()
        
        # Check if index exists
        index_exists = await search_service.es.indices.exists(index=search_service.index_name)
        
        # Get document count
        total_documents = 0
        if index_exists:
            stats = await search_service.es.indices.stats(index=search_service.index_name)
            total_documents = stats["indices"][search_service.index_name]["total"]["docs"]["count"]
        
        status_msg = "healthy" if es_connected and index_exists else "unhealthy"
        
        return SearchHealthCheck(
            status=status_msg,
            elasticsearch_connected=es_connected,
            index_exists=index_exists,
            total_documents=total_documents,
            last_index_update=None  # TODO: Track last update
        )
        
    except Exception as e:
        logger.error(f"Search health check error: {e}")
        return SearchHealthCheck(
            status="error",
            elasticsearch_connected=False,
            index_exists=False,
            total_documents=0,
            last_index_update=None
        )

# Admin endpoints
@admin_router.post("/search/reindex", response_model=ReindexResponse)
async def reindex_all_products(
    reindex_request: ReindexRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Reindex all products in search (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        start_time = time.time()
        
        # Get all products with categories
        products_with_categories = await get_all_products_with_categories(db)
        total_products = len(products_with_categories)
        
        if total_products == 0:
            return ReindexResponse(
                success=True,
                total_products=0,
                indexed_products=0,
                failed_products=0,
                execution_time_ms=0,
                message="No products to index"
            )
        
        # Perform reindex
        success = await search_service.reindex_all_products(products_with_categories)
        
        execution_time = (time.time() - start_time) * 1000
        
        if success:
            message = f"Successfully reindexed {total_products} products"
            indexed_products = total_products
            failed_products = 0
        else:
            message = f"Reindex completed with some failures"
            indexed_products = total_products  # Approximate
            failed_products = 0  # Approximate
        
        logger.info(f"Reindex completed by admin {current_user.id}: {message}")
        
        return ReindexResponse(
            success=success,
            total_products=total_products,
            indexed_products=indexed_products,
            failed_products=failed_products,
            execution_time_ms=execution_time,
            message=message
        )
        
    except Exception as e:
        logger.error(f"Reindex error: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred during reindex. Please check logs."
        )

@admin_router.post("/search/products/{product_id}/index")
async def index_single_product(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Index a single product in search (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        product, category = await get_product_with_category(product_id, db)
        
        success = await search_service.index_product(product, category)
        
        if success:
            logger.info(f"Product {product_id} indexed by admin {current_user.id}")
            return {"message": f"Product {product_id} indexed successfully"}
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to index product {product_id}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error indexing product {product_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while indexing the product"
        )

@admin_router.delete("/search/products/{product_id}")
async def remove_product_from_search(
    product_id: int,
    current_user: User = Depends(get_current_user)
):
    """Remove a product from search index (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        success = await search_service.delete_product(product_id)
        
        if success:
            logger.info(f"Product {product_id} removed from search by admin {current_user.id}")
            return {"message": f"Product {product_id} removed from search successfully"}
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to remove product {product_id} from search"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing product {product_id} from search: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while removing the product from search"
        )

@admin_router.get("/search/analytics")
async def get_search_analytics(
    current_user: User = Depends(get_current_user)
):
    """Get search analytics (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        analytics = await search_service.get_search_analytics()
        return analytics
        
    except Exception as e:
        logger.error(f"Error getting search analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while retrieving search analytics"
        )
