"""
Search-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from decimal import Decimal
from enum import Enum

class SortOption(str, Enum):
    """Product sorting options"""
    RELEVANCE = "relevance"
    PRICE_LOW = "price_low"
    PRICE_HIGH = "price_high"
    NEWEST = "newest"
    RATING = "rating"
    POPULARITY = "popularity"

class SearchFilters(BaseModel):
    """Search filters for products"""
    category_id: Optional[int] = Field(None, description="Filter by category ID")
    brand: Optional[str] = Field(None, description="Filter by brand")
    min_price: Optional[Decimal] = Field(None, ge=0, description="Minimum price filter")
    max_price: Optional[Decimal] = Field(None, ge=0, description="Maximum price filter")
    currency: Optional[str] = Field(None, description="Filter by currency code")
    rating_min: Optional[float] = Field(None, ge=0, le=5, description="Minimum rating filter")
    in_stock: Optional[bool] = Field(None, description="Filter by stock availability")
    tags: Optional[List[str]] = Field(None, description="Filter by product tags")

class SearchRequest(BaseModel):
    """Product search request"""
    query: str = Field(..., min_length=1, max_length=200, description="Search query")
    filters: Optional[SearchFilters] = Field(None, description="Search filters")
    sort_by: SortOption = Field(SortOption.RELEVANCE, description="Sorting option")
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(20, ge=1, le=100, description="Items per page")
    language: str = Field("en", description="Search language (en/sw)")

class SearchSuggestion(BaseModel):
    """Search suggestion response"""
    text: str = Field(..., description="Suggested search term")
    score: float = Field(..., description="Suggestion relevance score")

class SearchHighlight(BaseModel):
    """Search result highlight"""
    field: str = Field(..., description="Field name")
    snippets: List[str] = Field(..., description="Highlighted text snippets")

class SearchResult(BaseModel):
    """Individual search result"""
    id: int = Field(..., description="Product ID")
    sku: str = Field(..., description="Product SKU")
    slug: Optional[str] = Field(None, description="Product slug")
    name: str = Field(..., description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    price: Decimal = Field(..., description="Product price")
    currency: str = Field(..., description="Price currency")
    category_id: Optional[int] = Field(None, description="Category ID")
    category_name: Optional[str] = Field(None, description="Category name")
    category_slug: Optional[str] = Field(None, description="Category slug")
    brand: Optional[str] = Field(None, description="Product brand")
    status: str = Field(..., description="Product status")
    is_active: bool = Field(..., description="Product active status")
    rating: float = Field(0.0, description="Average rating")
    review_count: int = Field(0, description="Number of reviews")
    created_at: Optional[str] = Field(None, description="Creation date")
    updated_at: Optional[str] = Field(None, description="Last update date")
    score: float = Field(..., description="Search relevance score")
    highlights: Optional[Dict[str, List[str]]] = Field(None, description="Search highlights")

class SearchAggregation(BaseModel):
    """Search aggregation result"""
    categories: List[Dict[str, Any]] = Field(default_factory=list, description="Category aggregations")
    brands: List[Dict[str, Any]] = Field(default_factory=list, description="Brand aggregations")
    price_ranges: List[Dict[str, Any]] = Field(default_factory=list, description="Price range aggregations")

class SearchResponse(BaseModel):
    """Complete search response"""
    results: List[SearchResult] = Field(..., description="Search results")
    total: int = Field(..., description="Total number of results")
    page: int = Field(..., description="Current page")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    query: str = Field(..., description="Original search query")
    filters_applied: Optional[SearchFilters] = Field(None, description="Applied filters")
    sort_by: SortOption = Field(..., description="Applied sorting")
    aggregations: SearchAggregation = Field(..., description="Search aggregations")
    suggestions: List[SearchSuggestion] = Field(default_factory=list, description="Search suggestions")
    execution_time_ms: float = Field(..., description="Search execution time in milliseconds")

class SearchAnalytics(BaseModel):
    """Search analytics data"""
    total_searches: int = Field(..., description="Total number of searches")
    popular_queries: List[Dict[str, Any]] = Field(..., description="Most popular search queries")
    search_trends: List[Dict[str, Any]] = Field(..., description="Search trends over time")
    zero_results_queries: List[str] = Field(..., description="Queries with no results")
    average_results_per_query: float = Field(..., description="Average results per search")

class ReindexRequest(BaseModel):
    """Request to reindex all products"""
    force: bool = Field(False, description="Force reindex even if index exists")
    update_ratings: bool = Field(True, description="Update product ratings during reindex")

class ReindexResponse(BaseModel):
    """Reindex operation response"""
    success: bool = Field(..., description="Reindex success status")
    total_products: int = Field(..., description="Total products processed")
    indexed_products: int = Field(..., description="Successfully indexed products")
    failed_products: int = Field(..., description="Failed to index products")
    execution_time_ms: float = Field(..., description="Reindex execution time")
    message: str = Field(..., description="Operation result message")

class SearchHealthCheck(BaseModel):
    """Search service health check response"""
    status: str = Field(..., description="Service status")
    elasticsearch_connected: bool = Field(..., description="Elasticsearch connection status")
    index_exists: bool = Field(..., description="Search index exists")
    total_documents: int = Field(..., description="Total indexed documents")
    last_index_update: Optional[str] = Field(None, description="Last index update timestamp")
