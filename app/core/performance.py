"""
Performance optimization utilities for Modish Mix Store Backend API
"""

import asyncio
import time
import logging
from typing import Dict, Any, Optional, List, Callable, TypeVar, Awaitable
from functools import wraps
from contextlib import asynccontextmanager
import json
import hashlib

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import QueuePool
from sqlalchemy import text, event
from sqlalchemy.orm import selectinload, joinedload, subqueryload
from sqlalchemy.sql import Select, Update, Delete, Insert

from app.core.config import settings

logger = logging.getLogger(__name__)

# Type variable for generic functions
T = TypeVar('T')

# Database connection pool configuration
DB_POOL_CONFIG = {
    "pool_size": 20,  # Number of connections to maintain
    "max_overflow": 30,  # Additional connections when pool is full
    "pool_pre_ping": True,  # Validate connections before use
    "pool_recycle": 3600,  # Recycle connections after 1 hour
    "pool_timeout": 30,  # Wait time for available connection
    "echo": settings.DATABASE_ECHO,  # SQL logging
}

# Query optimization settings
QUERY_OPTIMIZATION = {
    "max_join_depth": 3,  # Maximum depth for joins
    "batch_size": 100,  # Batch size for bulk operations
    "timeout_seconds": 30,  # Query timeout
    "enable_query_cache": True,  # Enable query result caching
}

class DatabaseOptimizer:
    """Database performance optimization utilities"""
    
    def __init__(self):
        self.query_cache: Dict[str, Any] = {}
        self.query_stats: Dict[str, Dict[str, Any]] = {}
        self.slow_query_threshold = 1.0  # 1 second
    
    async def optimize_query(self, query: Select) -> Select:
        """Optimize SQLAlchemy query for better performance"""
        # Add selectinload for relationships to avoid N+1 queries
        # This is a simplified version - in production, analyze the query structure
        
        # Example optimization: if query involves products with variants
        # query = query.options(selectinload(Product.variants))
        
        return query
    
    def add_query_monitoring(self, query: Select) -> Select:
        """Add monitoring to track query performance"""
        # Add query execution time tracking
        # This would be implemented with SQLAlchemy event listeners
        
        return query
    
    async def execute_with_timeout(self, session: AsyncSession, query: Select, timeout: int = 30) -> Any:
        """Execute query with timeout"""
        try:
            # Set query timeout
            result = await asyncio.wait_for(
                session.execute(query),
                timeout=timeout
            )
            return result
        except asyncio.TimeoutError:
            logger.error(f"Query timeout after {timeout} seconds")
            raise Exception(f"Query timeout after {timeout} seconds")
    
    def get_query_hash(self, query: Select) -> str:
        """Generate hash for query caching"""
        query_str = str(query.compile(compile_kwargs={"literal_binds": True}))
        return hashlib.md5(query_str.encode()).hexdigest()
    
    async def cache_query_result(self, query_hash: str, result: Any, ttl: int = 300) -> None:
        """Cache query result"""
        if QUERY_OPTIMIZATION["enable_query_cache"]:
            self.query_cache[query_hash] = {
                "result": result,
                "timestamp": time.time(),
                "ttl": ttl
            }
    
    def get_cached_result(self, query_hash: str) -> Optional[Any]:
        """Get cached query result"""
        if not QUERY_OPTIMIZATION["enable_query_cache"]:
            return None
        
        cached = self.query_cache.get(query_hash)
        if cached and (time.time() - cached["timestamp"]) < cached["ttl"]:
            return cached["result"]
        
        # Remove expired cache entry
        if cached:
            del self.query_cache[query_hash]
        
        return None

class ConnectionPoolManager:
    """Database connection pool management"""
    
    def __init__(self):
        self.engine = None
        self.session_factory = None
        self.pool_stats = {}
    
    async def initialize_pool(self, database_url: str) -> None:
        """Initialize database connection pool"""
        try:
            self.engine = create_async_engine(
                database_url,
                **DB_POOL_CONFIG
            )
            
            self.session_factory = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            
            # Monitor pool statistics
            await self._monitor_pool_stats()
            
            logger.info("Database connection pool initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise
    
    async def _monitor_pool_stats(self) -> None:
        """Monitor connection pool statistics"""
        if self.engine:
            pool = self.engine.pool
            self.pool_stats = {
                "pool_size": pool.size(),
                "checked_in": pool.checkedin(),
                "checked_out": pool.checkedout(),
                "overflow": pool.overflow(),
                "invalid": pool.invalid()
            }
            
            logger.debug(f"Pool stats: {self.pool_stats}")
    
    async def get_session(self) -> AsyncSession:
        """Get database session from pool"""
        if not self.session_factory:
            raise Exception("Database pool not initialized")
        
        return self.session_factory()
    
    async def close_pool(self) -> None:
        """Close database connection pool"""
        if self.engine:
            await self.engine.dispose()
            logger.info("Database connection pool closed")

class QueryOptimizer:
    """Query optimization utilities"""
    
    @staticmethod
    def optimize_joins(query: Select, max_depth: int = 3) -> Select:
        """Optimize query joins to prevent excessive depth"""
        # This is a simplified implementation
        # In production, you would analyze the query structure and optimize accordingly
        
        return query
    
    @staticmethod
    def add_eager_loading(query: Select, relationships: List[str]) -> Select:
        """Add eager loading for relationships to avoid N+1 queries"""
        # Example: query = query.options(selectinload(Product.variants))
        return query
    
    @staticmethod
    def paginate_query(query: Select, page: int, page_size: int) -> Select:
        """Add pagination to query"""
        offset = (page - 1) * page_size
        return query.offset(offset).limit(page_size)
    
    @staticmethod
    def add_query_hints(query: Select, hints: Dict[str, Any]) -> Select:
        """Add database-specific query hints"""
        # This would be database-specific (PostgreSQL, MySQL, etc.)
        return query

class CacheManager:
    """Application-level caching management"""
    
    def __init__(self):
        self.cache: Dict[str, Any] = {}
        self.cache_stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0
        }
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        if key in self.cache:
            cache_entry = self.cache[key]
            # Check if expired
            if time.time() < cache_entry["expires_at"]:
                self.cache_stats["hits"] += 1
                return cache_entry["value"]
            else:
                # Remove expired entry
                del self.cache[key]
        
        self.cache_stats["misses"] += 1
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 300) -> None:
        """Set value in cache with TTL"""
        self.cache[key] = {
            "value": value,
            "expires_at": time.time() + ttl
        }
        self.cache_stats["sets"] += 1
    
    async def delete(self, key: str) -> None:
        """Delete value from cache"""
        if key in self.cache:
            del self.cache[key]
            self.cache_stats["deletes"] += 1
    
    async def clear_expired(self) -> None:
        """Clear expired cache entries"""
        current_time = time.time()
        expired_keys = [
            key for key, data in self.cache.items()
            if data["expires_at"] < current_time
        ]
        
        for key in expired_keys:
            await self.delete(key)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        total_requests = self.cache_stats["hits"] + self.cache_stats["misses"]
        hit_rate = (self.cache_stats["hits"] / total_requests * 100) if total_requests > 0 else 0
        
        return {
            **self.cache_stats,
            "hit_rate": hit_rate,
            "cache_size": len(self.cache)
        }

# Performance monitoring decorators
def monitor_performance(operation_name: str = None):
    """Decorator to monitor function performance"""
    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            start_time = time.time()
            operation = operation_name or func.__name__
            
            try:
                result = await func(*args, **kwargs)
                execution_time = time.time() - start_time
                
                # Log slow operations
                if execution_time > 1.0:
                    logger.warning(f"Slow operation detected: {operation} took {execution_time:.2f}s")
                
                # Record performance metrics
                logger.debug(f"Operation {operation} completed in {execution_time:.3f}s")
                
                return result
                
            except Exception as e:
                execution_time = time.time() - start_time
                logger.error(f"Operation {operation} failed after {execution_time:.3f}s: {e}")
                raise
        
        return wrapper
    return decorator

def cache_result(ttl: int = 300, key_prefix: str = ""):
    """Decorator to cache function results"""
    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # Generate cache key
            cache_key = f"{key_prefix}:{func.__name__}:{hash(str(args) + str(sorted(kwargs.items())))}"
            
            # Try to get from cache
            cache_manager = CacheManager()  # In production, use singleton
            cached_result = await cache_manager.get(cache_key)
            
            if cached_result is not None:
                return cached_result
            
            # Execute function and cache result
            result = await func(*args, **kwargs)
            await cache_manager.set(cache_key, result, ttl)
            
            return result
        
        return wrapper
    return decorator

# Global instances
db_optimizer = DatabaseOptimizer()
connection_pool = ConnectionPoolManager()
cache_manager = CacheManager()

# Performance monitoring context manager
@asynccontextmanager
async def performance_monitor(operation_name: str):
    """Context manager for performance monitoring"""
    start_time = time.time()
    try:
        yield
    finally:
        execution_time = time.time() - start_time
        logger.debug(f"Operation {operation_name} completed in {execution_time:.3f}s")
        
        if execution_time > 1.0:
            logger.warning(f"Slow operation detected: {operation_name} took {execution_time:.2f}s")
