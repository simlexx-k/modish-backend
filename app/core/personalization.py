"""
Personalization Engine for Modish Mix Store Backend
Provides ML-based recommendations, user behavior tracking, and dynamic pricing
"""
import asyncio
import json
import time
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.core.config import settings
from app.models.user import User
from app.models.product import Product
from app.models.product_variants import ProductVariant
from app.models.order import Order, OrderItem
from app.models.review import Review
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class UserBehavior:
    """User behavior data for personalization"""
    user_id: int
    product_views: List[int]  # Product IDs
    cart_adds: List[int]      # Product IDs
    purchases: List[int]      # Product IDs
    search_queries: List[str]
    category_preferences: Dict[str, int]  # Category -> count
    price_range: Tuple[float, float]
    last_activity: datetime
    session_duration: float
    bounce_rate: float

@dataclass
class ProductSimilarity:
    """Product similarity data for recommendations"""
    product_id: int
    similar_products: List[Tuple[int, float]]  # (product_id, similarity_score)
    category_similarity: Dict[str, float]
    price_similarity: float
    popularity_score: float

@dataclass
class RecommendationResult:
    """Result of product recommendation"""
    product_id: int
    score: float
    reason: str
    confidence: float
    category: str
    price: float

class PersonalizationEngine:
    """Main personalization engine for recommendations and dynamic pricing"""
    
    def __init__(self):
        self.cache_ttl = 3600  # 1 hour cache
        self.min_interactions = 3
        self.similarity_threshold = 0.3
        self.max_recommendations = 20
        
    async def get_user_recommendations(
        self, 
        user_id: int, 
        limit: int = 10,
        include_reasons: bool = True
    ) -> List[RecommendationResult]:
        """Get personalized product recommendations for a user"""
        try:
            # Get user behavior data
            behavior = await self._get_user_behavior(user_id)
            if not behavior:
                return await self._get_popular_products(limit)
            
            # Generate recommendations using multiple strategies
            recommendations = []
            
            # 1. Collaborative filtering (users with similar behavior)
            cf_recommendations = await self._collaborative_filtering(behavior, limit)
            recommendations.extend(cf_recommendations)
            
            # 2. Content-based filtering (similar to previously viewed/purchased)
            cb_recommendations = await self._content_based_filtering(behavior, limit)
            recommendations.extend(cb_recommendations)
            
            # 3. Category-based recommendations
            cat_recommendations = await self._category_based_recommendations(behavior, limit)
            recommendations.extend(cat_recommendations)
            
            # 4. Price-based recommendations
            price_recommendations = await self._price_based_recommendations(behavior, limit)
            recommendations.extend(price_recommendations)
            
            # Combine and rank recommendations
            final_recommendations = await self._rank_recommendations(
                recommendations, behavior, limit
            )
            
            return final_recommendations[:limit]
            
        except Exception as e:
            logger.error(f"Error generating recommendations for user {user_id}: {e}")
            return await self._get_popular_products(limit)
    
    async def get_product_recommendations(
        self, 
        product_id: int, 
        limit: int = 10
    ) -> List[RecommendationResult]:
        """Get similar products for a given product"""
        try:
            # Get product details
            async with get_db() as db:
                product = await self._get_product_with_details(db, product_id)
                if not product:
                    return []
                
                # Find similar products
                similar_products = await self._find_similar_products(product, limit)
                
                # Convert to recommendation results
                recommendations = []
                for prod_id, similarity_score in similar_products:
                    prod_details = await self._get_product_with_details(db, prod_id)
                    if prod_details:
                        recommendations.append(RecommendationResult(
                            product_id=prod_id,
                            score=similarity_score,
                            reason=f"Similar to {product.name}",
                            confidence=similarity_score,
                            category=prod_details.category.name if prod_details.category else "Unknown",
                            price=prod_details.price
                        ))
                
                return sorted(recommendations, key=lambda x: x.score, reverse=True)[:limit]
                
        except Exception as e:
            logger.error(f"Error generating product recommendations for {product_id}: {e}")
            return []
    
    async def get_dynamic_pricing(
        self, 
        product_id: int, 
        user_id: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Get dynamic pricing recommendations for a product"""
        try:
            async with get_db() as db:
                product = await self._get_product_with_details(db, product_id)
                if not product:
                    return {"error": "Product not found"}
                
                base_price = product.price
                pricing_data = {
                    "product_id": product_id,
                    "base_price": base_price,
                    "current_price": base_price,
                    "recommended_price": base_price,
                    "price_factors": {},
                    "confidence": 0.8
                }
                
                # Apply dynamic pricing factors
                if context:
                    # Seasonal pricing
                    seasonal_factor = await self._get_seasonal_pricing_factor(product, context)
                    if seasonal_factor != 1.0:
                        pricing_data["price_factors"]["seasonal"] = seasonal_factor
                        pricing_data["recommended_price"] *= seasonal_factor
                    
                    # Demand-based pricing
                    demand_factor = await self._get_demand_pricing_factor(product, context)
                    if demand_factor != 1.0:
                        pricing_data["price_factors"]["demand"] = demand_factor
                        pricing_data["recommended_price"] *= demand_factor
                    
                    # Competition-based pricing
                    competition_factor = await self._get_competition_pricing_factor(product, context)
                    if competition_factor != 1.0:
                        pricing_data["price_factors"]["competition"] = competition_factor
                        pricing_data["recommended_price"] *= competition_factor
                
                # User-specific pricing (loyalty, VIP status)
                if user_id:
                    user_factor = await self._get_user_pricing_factor(user_id, product)
                    if user_factor != 1.0:
                        pricing_data["price_factors"]["user_loyalty"] = user_factor
                        pricing_data["recommended_price"] *= user_factor
                
                # Ensure price is within reasonable bounds
                min_price = base_price * 0.7  # 30% discount max
                max_price = base_price * 1.5  # 50% markup max
                pricing_data["recommended_price"] = max(min_price, min(max_price, pricing_data["recommended_price"]))
                
                return pricing_data
                
        except Exception as e:
            logger.error(f"Error calculating dynamic pricing for product {product_id}: {e}")
            return {"error": str(e)}
    
    async def track_user_behavior(
        self, 
        user_id: int, 
        action: str, 
        data: Dict[str, Any]
    ) -> bool:
        """Track user behavior for personalization"""
        try:
            # Store behavior data (in production, this would go to a dedicated analytics store)
            logger.info(f"Tracking user behavior: {user_id} - {action} - {data}")
            
            # Update user behavior cache
            await self._update_behavior_cache(user_id, action, data)
            
            return True
            
        except Exception as e:
            logger.error(f"Error tracking user behavior: {e}")
            return False
    
    async def _get_user_behavior(self, user_id: int) -> Optional[UserBehavior]:
        """Get comprehensive user behavior data"""
        try:
            async with get_db() as db:
                # Get user's product interactions
                product_views = await self._get_user_product_views(db, user_id)
                cart_adds = await self._get_user_cart_adds(db, user_id)
                purchases = await self._get_user_purchases(db, user_id)
                search_queries = await self._get_user_search_queries(db, user_id)
                category_preferences = await self._get_user_category_preferences(db, user_id)
                price_range = await self._get_user_price_range(db, user_id)
                
                if len(product_views) + len(cart_adds) + len(purchases) < self.min_interactions:
                    return None
                
                return UserBehavior(
                    user_id=user_id,
                    product_views=product_views,
                    cart_adds=cart_adds,
                    purchases=purchases,
                    search_queries=search_queries,
                    category_preferences=category_preferences,
                    price_range=price_range,
                    last_activity=datetime.utcnow(),
                    session_duration=0.0,  # Would be calculated from session data
                    bounce_rate=0.0  # Would be calculated from session data
                )
                
        except Exception as e:
            logger.error(f"Error getting user behavior for {user_id}: {e}")
            return None
    
    async def _collaborative_filtering(
        self, 
        behavior: UserBehavior, 
        limit: int
    ) -> List[RecommendationResult]:
        """Find products liked by users with similar behavior"""
        try:
            # Find users with similar behavior patterns
            similar_users = await self._find_similar_users(behavior)
            
            # Get products they liked
            recommended_products = []
            for similar_user_id in similar_users:
                user_purchases = await self._get_user_purchases(similar_user_id)
                for product_id in user_purchases:
                    if product_id not in behavior.purchases:
                        recommended_products.append(product_id)
            
            # Convert to recommendation results
            results = []
            for product_id in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(RecommendationResult(
                        product_id=product_id,
                        score=0.8,  # Base score for collaborative filtering
                        reason="Liked by users with similar taste",
                        confidence=0.7,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0)
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in collaborative filtering: {e}")
            return []
    
    async def _content_based_filtering(
        self, 
        behavior: UserBehavior, 
        limit: int
    ) -> List[RecommendationResult]:
        """Find products similar to what the user has interacted with"""
        try:
            # Get products user has interacted with
            interacted_products = set(behavior.product_views + behavior.cart_adds + behavior.purchases)
            
            recommended_products = []
            for product_id in list(interacted_products)[:10]:  # Limit to avoid too many queries
                similar_products = await self._find_similar_products_by_id(product_id, limit // 2)
                for similar_id, similarity_score in similar_products:
                    if similar_id not in interacted_products and similarity_score > self.similarity_threshold:
                        recommended_products.append((similar_id, similarity_score))
            
            # Convert to recommendation results
            results = []
            for product_id, similarity_score in sorted(recommended_products, key=lambda x: x[1], reverse=True)[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(RecommendationResult(
                        product_id=product_id,
                        score=similarity_score,
                        reason="Similar to products you've viewed",
                        confidence=similarity_score,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0)
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in content-based filtering: {e}")
            return []
    
    async def _category_based_recommendations(
        self, 
        behavior: UserBehavior, 
        limit: int
    ) -> List[RecommendationResult]:
        """Get recommendations based on user's category preferences"""
        try:
            # Get top categories user prefers
            top_categories = sorted(
                behavior.category_preferences.items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:3]
            
            recommended_products = []
            for category_name, _ in top_categories:
                category_products = await self._get_popular_products_in_category(category_name, limit // 3)
                for product_id in category_products:
                    if product_id not in behavior.purchases:
                        recommended_products.append(product_id)
            
            # Convert to recommendation results
            results = []
            for product_id in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(RecommendationResult(
                        product_id=product_id,
                        score=0.7,  # Base score for category-based
                        reason=f"Popular in {product_details.get('category', 'Unknown')}",
                        confidence=0.6,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0)
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in category-based recommendations: {e}")
            return []
    
    async def _price_based_recommendations(
        self, 
        behavior: UserBehavior, 
        limit: int
    ) -> List[RecommendationResult]:
        """Get recommendations based on user's price preferences"""
        try:
            min_price, max_price = behavior.price_range
            
            # Find products within user's preferred price range
            price_range_products = await self._get_products_in_price_range(min_price, max_price, limit)
            
            # Filter out already purchased products
            recommended_products = [pid for pid in price_range_products if pid not in behavior.purchases]
            
            # Convert to recommendation results
            results = []
            for product_id in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(RecommendationResult(
                        product_id=product_id,
                        score=0.6,  # Base score for price-based
                        reason="Within your preferred price range",
                        confidence=0.5,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0)
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in price-based recommendations: {e}")
            return []
    
    async def _rank_recommendations(
        self, 
        recommendations: List[RecommendationResult], 
        behavior: UserBehavior, 
        limit: int
    ) -> List[RecommendationResult]:
        """Rank and deduplicate recommendations"""
        try:
            # Remove duplicates
            seen_products = set()
            unique_recommendations = []
            
            for rec in recommendations:
                if rec.product_id not in seen_products:
                    seen_products.add(rec.product_id)
                    unique_recommendations.append(rec)
            
            # Sort by score and confidence
            ranked_recommendations = sorted(
                unique_recommendations,
                key=lambda x: (x.score, x.confidence),
                reverse=True
            )
            
            return ranked_recommendations[:limit]
            
        except Exception as e:
            logger.error(f"Error ranking recommendations: {e}")
            return recommendations[:limit]
    
    async def _get_popular_products(self, limit: int) -> List[RecommendationResult]:
        """Get popular products as fallback recommendations"""
        try:
            async with get_db() as db:
                # Get products with highest sales/popularity
                popular_products = await self._get_popular_products_from_db(db, limit)
                
                results = []
                for product in popular_products:
                    results.append(RecommendationResult(
                        product_id=product.id,
                        score=0.5,  # Base score for popular products
                        reason="Popular product",
                        confidence=0.4,
                        category=product.category.name if product.category else "Unknown",
                        price=product.price
                    ))
                
                return results
                
        except Exception as e:
            logger.error(f"Error getting popular products: {e}")
            return []
    
    # Helper methods for database queries
    async def _get_user_product_views(self, db: AsyncSession, user_id: int) -> List[int]:
        """Get products viewed by user (placeholder implementation)"""
        # In production, this would query a user_activity table
        return []
    
    async def _get_user_cart_adds(self, db: AsyncSession, user_id: int) -> List[int]:
        """Get products added to cart by user"""
        try:
            # Use OrderItem with DRAFT status as cart items
            result = await db.execute(
                select(OrderItem.product_variant_id)
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.user_id == user_id)
                .where(Order.status == "draft")
            )
            cart_items = result.scalars().all()
            
            # Get product IDs from variant IDs
            product_ids = []
            for variant_id in cart_items:
                variant = await db.get(ProductVariant, variant_id)
                if variant and variant.product_id:
                    product_ids.append(variant.product_id)
            
            return list(set(product_ids))
            
        except Exception as e:
            logger.error(f"Error getting user cart adds: {e}")
            return []
    
    async def _get_user_purchases(self, db: AsyncSession, user_id: int) -> List[int]:
        """Get products purchased by user"""
        try:
            result = await db.execute(
                select(OrderItem.product_variant_id)
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            order_items = result.scalars().all()
            
            # Get product IDs from variant IDs
            product_ids = []
            for variant_id in order_items:
                variant = await db.get(ProductVariant, variant_id)
                if variant and variant.product_id:
                    product_ids.append(variant.product_id)
            
            return list(set(product_ids))
            
        except Exception as e:
            logger.error(f"Error getting user purchases: {e}")
            return []
    
    async def _get_user_search_queries(self, db: AsyncSession, user_id: int) -> List[str]:
        """Get user's search queries (placeholder implementation)"""
        # In production, this would query a search_log table
        return []
    
    async def _get_user_category_preferences(self, db: AsyncSession, user_id: int) -> Dict[str, int]:
        """Get user's category preferences based on interactions"""
        try:
            # Get products user has interacted with
            cart_products = await self._get_user_cart_adds(db, user_id)
            purchased_products = await self._get_user_purchases(db, user_id)
            
            all_product_ids = cart_products + purchased_products
            
            if not all_product_ids:
                return {}
            
            # Get categories for these products
            result = await db.execute(
                select(Product.category_id)
                .where(Product.id.in_(all_product_ids))
            )
            category_ids = result.scalars().all()
            
            # Count category occurrences
            category_counts = Counter(category_ids)
            
            # Convert to category names
            category_preferences = {}
            for category_id, count in category_counts.items():
                if category_id:
                    # In production, you'd get the category name from a categories table
                    category_preferences[f"category_{category_id}"] = count
            
            return category_preferences
            
        except Exception as e:
            logger.error(f"Error getting user category preferences: {e}")
            return {}
    
    async def _get_user_price_range(self, db: AsyncSession, user_id: int) -> Tuple[float, float]:
        """Get user's preferred price range based on interactions"""
        try:
            # Get products user has interacted with
            cart_products = await self._get_user_cart_adds(db, user_id)
            purchased_products = await self._get_user_purchases(db, user_id)
            
            all_product_ids = cart_products + purchased_products
            
            if not all_product_ids:
                return (0.0, 10000.0)  # Default range
            
            # Get prices for these products
            result = await db.execute(
                select(Product.price)
                .where(Product.id.in_(all_product_ids))
            )
            prices = result.scalars().all()
            
            if not prices:
                return (0.0, 10000.0)
            
            min_price = min(prices)
            max_price = max(prices)
            
            # Expand range slightly
            price_range = max_price - min_price
            expanded_min = max(0, min_price - price_range * 0.2)
            expanded_max = max_price + price_range * 0.2
            
            return (expanded_min, expanded_max)
            
        except Exception as e:
            logger.error(f"Error getting user price range: {e}")
            return (0.0, 10000.0)
    
    async def _find_similar_users(self, behavior: UserBehavior) -> List[int]:
        """Find users with similar behavior patterns (placeholder implementation)"""
        # In production, this would use collaborative filtering algorithms
        return []
    
    async def _find_similar_products_by_id(self, product_id: int, limit: int) -> List[Tuple[int, float]]:
        """Find products similar to a given product (placeholder implementation)"""
        # In production, this would use content-based filtering algorithms
        return []
    
    async def _get_popular_products_in_category(self, category_name: str, limit: int) -> List[int]:
        """Get popular products in a specific category (placeholder implementation)"""
        # In production, this would query products by category and sort by popularity
        return []
    
    async def _get_products_in_price_range(self, min_price: float, max_price: float, limit: int) -> List[int]:
        """Get products within a price range (placeholder implementation)"""
        # In production, this would query products by price range
        return []
    
    async def _get_popular_products_from_db(self, db: AsyncSession, limit: int) -> List[Product]:
        """Get popular products from database"""
        try:
            # Get products with highest sales
            result = await db.execute(
                select(Product)
                .options(selectinload(Product.category))
                .order_by(Product.created_at.desc())
                .limit(limit)
            )
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting popular products from DB: {e}")
            return []
    
    async def _get_product_with_details(self, db: AsyncSession, product_id: int) -> Optional[Product]:
        """Get product with all necessary details"""
        try:
            result = await db.execute(
                select(Product)
                .options(selectinload(Product.category))
                .where(Product.id == product_id)
            )
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting product {product_id}: {e}")
            return None
    
    async def _get_product_basic_details(self, product_id: int) -> Optional[Dict[str, Any]]:
        """Get basic product details for recommendations"""
        try:
            async with get_db() as db:
                product = await self._get_product_with_details(db, product_id)
                if product:
                    return {
                        "id": product.id,
                        "name": product.name,
                        "category": product.category.name if product.category else "Unknown",
                        "price": product.price
                    }
                return None
                
        except Exception as e:
            logger.error(f"Error getting product basic details for {product_id}: {e}")
            return None
    
    async def _find_similar_products(self, product: Product, limit: int) -> List[Tuple[int, float]]:
        """Find similar products based on various factors (placeholder implementation)"""
        # In production, this would use sophisticated similarity algorithms
        return []
    
    async def _get_seasonal_pricing_factor(self, product: Product, context: Dict[str, Any]) -> float:
        """Get seasonal pricing factor (placeholder implementation)"""
        # In production, this would analyze seasonal trends
        return 1.0
    
    async def _get_demand_pricing_factor(self, product: Product, context: Dict[str, Any]) -> float:
        """Get demand-based pricing factor (placeholder implementation)"""
        # In production, this would analyze demand patterns
        return 1.0
    
    async def _get_competition_pricing_factor(self, product: Product, context: Dict[str, Any]) -> float:
        """Get competition-based pricing factor (placeholder implementation)"""
        # In production, this would analyze competitor pricing
        return 1.0
    
    async def _get_user_pricing_factor(self, user_id: int, product: Product) -> float:
        """Get user-specific pricing factor (placeholder implementation)"""
        # In production, this would consider user loyalty, VIP status, etc.
        return 1.0
    
    async def _update_behavior_cache(self, user_id: int, action: str, data: Dict[str, Any]):
        """Update behavior cache (placeholder implementation)"""
        # In production, this would update a Redis cache or similar
        pass

# Global instance
personalization_engine = PersonalizationEngine()
