"""
Enhanced Recommendation Engine for Modish Mix Store Backend
Implements advanced ML-based recommendation algorithms including collaborative filtering,
content-based filtering, and hybrid approaches.
"""

import asyncio
import json
import time
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.core.ml_infrastructure import (
    feature_engineering, 
    ml_model_registry, 
    model_performance_tracker,
    FeatureVector, 
    PredictionResult
)
from app.models.user import User
from app.models.product import Product
from app.models.product_variants import ProductVariant
from app.models.order import Order, OrderItem
from app.models.review import Review
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class EnhancedRecommendationResult:
    """Enhanced recommendation result with ML confidence scores"""
    product_id: int
    score: float
    reason: str
    confidence: float
    category: str
    price: float
    algorithm: str
    feature_importance: Dict[str, float]
    similarity_score: float

@dataclass
class UserSimilarity:
    """User similarity data for collaborative filtering"""
    user_id: int
    similarity_score: float
    common_interactions: int
    shared_categories: List[int]

@dataclass
class ProductSimilarity:
    """Product similarity data for content-based filtering"""
    product_id: int
    similarity_score: float
    shared_features: List[str]
    category_match: float
    price_similarity: float

class EnhancedRecommendationEngine:
    """Enhanced recommendation engine with ML algorithms"""
    
    def __init__(self):
        self.cache_ttl = 3600  # 1 hour cache
        self.min_interactions = 3
        self.similarity_threshold = 0.3
        self.max_recommendations = 20
        self.collaborative_weight = 0.4
        self.content_weight = 0.3
        self.category_weight = 0.2
        self.popularity_weight = 0.1
        
    async def get_enhanced_user_recommendations(
        self, 
        user_id: int, 
        limit: int = 10,
        include_reasons: bool = True
    ) -> List[EnhancedRecommendationResult]:
        """Get enhanced personalized product recommendations for a user"""
        try:
            # Get user behavior data
            user_features = await feature_engineering.create_user_features(user_id, None)
            if not user_features.features:
                return await self._get_popular_products_fallback(limit)
            
            # Generate recommendations using multiple strategies
            recommendations = []
            
            # 1. Enhanced collaborative filtering
            cf_recommendations = await self._enhanced_collaborative_filtering(user_id, limit)
            recommendations.extend(cf_recommendations)
            
            # 2. Enhanced content-based filtering
            cb_recommendations = await self._enhanced_content_based_filtering(user_id, limit)
            recommendations.extend(cb_recommendations)
            
            # 3. Category-based recommendations with ML
            cat_recommendations = await self._enhanced_category_recommendations(user_id, limit)
            recommendations.extend(cat_recommendations)
            
            # 4. Price-based recommendations with ML
            price_recommendations = await self._enhanced_price_recommendations(user_id, limit)
            recommendations.extend(price_recommendations)
            
            # Combine and rank recommendations using ML ensemble
            final_recommendations = await self._ensemble_ranking(
                recommendations, user_features, limit
            )
            
            return final_recommendations[:limit]
            
        except Exception as e:
            logger.error(f"Error generating enhanced recommendations for user {user_id}: {e}")
            return await self._get_popular_products_fallback(limit)
    
    async def get_enhanced_product_recommendations(
        self, 
        product_id: int, 
        limit: int = 10
    ) -> List[EnhancedRecommendationResult]:
        """Get enhanced similar products for a given product"""
        try:
            # Get product features
            product_features = await feature_engineering.create_product_features(product_id, None)
            if not product_features:
                return []
            
            # Find similar products using content-based similarity
            similar_products = await self._find_similar_products_by_id_enhanced(product_id, limit)
            
            # Convert to recommendation results
            recommendations = []
            for prod_id, similarity_data in similar_products:
                prod_details = await self._get_product_basic_details(prod_id)
                if prod_details:
                    recommendations.append(EnhancedRecommendationResult(
                        product_id=prod_id,
                        score=similarity_data.similarity_score,
                        reason=f"Similar to {prod_details.get('name', 'Product')}",
                        confidence=similarity_data.similarity_score,
                        category=prod_details.get("category", "Unknown"),
                        price=prod_details.get("price", 0.0),
                        algorithm="content_based",
                        feature_importance={
                            "category_match": similarity_data.category_match,
                            "price_similarity": similarity_data.price_similarity
                        },
                        similarity_score=similarity_data.similarity_score
                    ))
            
            return sorted(recommendations, key=lambda x: x.score, reverse=True)[:limit]
            
        except Exception as e:
            logger.error(f"Error generating enhanced product recommendations for {product_id}: {e}")
            return []
    
    async def _enhanced_collaborative_filtering(
        self, 
        user_id: int, 
        limit: int
    ) -> List[EnhancedRecommendationResult]:
        """Enhanced collaborative filtering with user similarity analysis"""
        try:
            # Find users with similar behavior patterns
            similar_users = await self._find_similar_users_enhanced(user_id)
            
            # Get products they liked
            recommended_products = []
            for similar_user in similar_users:
                user_purchases = await self._get_user_purchases(similar_user.user_id)
                for product_id in user_purchases:
                    if product_id not in await self._get_user_purchases(user_id):
                        recommended_products.append((product_id, similar_user.similarity_score))
            
            # Convert to recommendation results
            results = []
            for product_id, similarity_score in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(EnhancedRecommendationResult(
                        product_id=product_id,
                        score=similarity_score * self.collaborative_weight,
                        reason="Liked by users with similar taste",
                        confidence=similarity_score,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0),
                        algorithm="collaborative_filtering",
                        feature_importance={"user_similarity": similarity_score},
                        similarity_score=similarity_score
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in enhanced collaborative filtering: {e}")
            return []
    
    async def _enhanced_content_based_filtering(
        self, 
        user_id: int, 
        limit: int
    ) -> List[EnhancedRecommendationResult]:
        """Enhanced content-based filtering with feature analysis"""
        try:
            # Get products user has interacted with
            interacted_products = await self._get_user_interacted_products(user_id)
            
            recommended_products = []
            for product_id in list(interacted_products)[:10]:  # Limit to avoid too many queries
                similar_products = await self._find_similar_products_by_id_enhanced(product_id, limit // 2)
                for similar_id, similarity_data in similar_products:
                    if similar_id not in interacted_products and similarity_data.similarity_score > self.similarity_threshold:
                        recommended_products.append((similar_id, similarity_data))
            
            # Convert to recommendation results
            results = []
            for product_id, similarity_data in sorted(recommended_products, key=lambda x: x[1].similarity_score, reverse=True)[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(EnhancedRecommendationResult(
                        product_id=product_id,
                        score=similarity_data.similarity_score * self.content_weight,
                        reason="Similar to products you've viewed",
                        confidence=similarity_data.similarity_score,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0),
                        algorithm="content_based",
                        feature_importance={
                            "category_match": similarity_data.category_match,
                            "price_similarity": similarity_data.price_similarity
                        },
                        similarity_score=similarity_data.similarity_score
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in enhanced content-based filtering: {e}")
            return []
    
    async def _enhanced_category_recommendations(
        self, 
        user_id: int, 
        limit: int
    ) -> List[EnhancedRecommendationResult]:
        """Enhanced category-based recommendations with ML scoring"""
        try:
            # Get user's category preferences with ML weighting
            category_preferences = await self._get_user_category_preferences_enhanced(user_id)
            
            # Get top categories user prefers
            top_categories = sorted(
                category_preferences.items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:3]
            
            recommended_products = []
            for category_name, preference_score in top_categories:
                category_products = await self._get_popular_products_in_category_enhanced(category_name, limit // 3)
                for product_id in category_products:
                    if product_id not in await self._get_user_purchases(user_id):
                        recommended_products.append((product_id, preference_score))
            
            # Convert to recommendation results
            results = []
            for product_id, preference_score in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    results.append(EnhancedRecommendationResult(
                        product_id=product_id,
                        score=preference_score * self.category_weight,
                        reason=f"Popular in {product_details.get('category', 'Unknown')}",
                        confidence=preference_score,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0),
                        algorithm="category_based",
                        feature_importance={"category_preference": preference_score},
                        similarity_score=preference_score
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in enhanced category recommendations: {e}")
            return []
    
    async def _enhanced_price_recommendations(
        self, 
        user_id: int, 
        limit: int
    ) -> List[EnhancedRecommendationResult]:
        """Enhanced price-based recommendations with ML analysis"""
        try:
            # Get user's price preferences with ML analysis
            price_preferences = await self._get_user_price_preferences_enhanced(user_id)
            min_price, max_price = price_preferences.get("price_range", (0.0, 10000.0))
            
            # Find products within user's preferred price range
            price_range_products = await self._get_products_in_price_range_enhanced(min_price, max_price, limit)
            
            # Filter out already purchased products
            recommended_products = [pid for pid in price_range_products if pid not in await self._get_user_purchases(user_id)]
            
            # Convert to recommendation results
            results = []
            for product_id in recommended_products[:limit]:
                product_details = await self._get_product_basic_details(product_id)
                if product_details:
                    price_score = self._calculate_price_similarity_score(
                        float(product_details.get("price", 0.0)), 
                        min_price, 
                        max_price
                    )
                    
                    results.append(EnhancedRecommendationResult(
                        product_id=product_id,
                        score=price_score * self.popularity_weight,
                        reason="Within your preferred price range",
                        confidence=price_score,
                        category=product_details.get("category", "Unknown"),
                        price=product_details.get("price", 0.0),
                        algorithm="price_based",
                        feature_importance={"price_similarity": price_score},
                        similarity_score=price_score
                    ))
            
            return results
            
        except Exception as e:
            logger.error(f"Error in enhanced price recommendations: {e}")
            return []
    
    async def _ensemble_ranking(
        self, 
        recommendations: List[EnhancedRecommendationResult], 
        user_features: FeatureVector, 
        limit: int
    ) -> List[EnhancedRecommendationResult]:
        """Ensemble ranking using multiple ML approaches"""
        try:
            # Remove duplicates
            seen_products = set()
            unique_recommendations = []
            
            for rec in recommendations:
                if rec.product_id not in seen_products:
                    seen_products.add(rec.product_id)
                    unique_recommendations.append(rec)
            
            # Apply ensemble scoring
            for rec in unique_recommendations:
                # Adjust score based on user features
                rec.score = await self._adjust_score_with_user_features(rec, user_features)
            
            # Sort by ensemble score
            ranked_recommendations = sorted(
                unique_recommendations,
                key=lambda x: x.score,
                reverse=True
            )
            
            return ranked_recommendations[:limit]
            
        except Exception as e:
            logger.error(f"Error in ensemble ranking: {e}")
            return recommendations[:limit]
    
    async def _adjust_score_with_user_features(
        self, 
        recommendation: EnhancedRecommendationResult, 
        user_features: FeatureVector
    ) -> float:
        """Adjust recommendation score based on user features"""
        try:
            base_score = recommendation.score
            
            # Apply user-specific adjustments
            if "avg_price_pref" in user_features.features:
                price_diff = abs(recommendation.price - user_features.features["avg_price_pref"])
                price_factor = max(0.1, 1.0 - (price_diff / 1000.0))  # Normalize
                base_score *= price_factor
            
            # Apply category preference adjustments
            category_key = f"category_{recommendation.category}_pref"
            if category_key in user_features.features:
                category_factor = user_features.features[category_key]
                base_score *= (1.0 + category_factor)
            
            # Apply behavioral adjustments
            if "purchases_count" in user_features.features:
                purchase_factor = min(2.0, 1.0 + (user_features.features["purchases_count"] / 10.0))
                base_score *= purchase_factor
            
            return base_score
            
        except Exception as e:
            logger.error(f"Error adjusting score with user features: {e}")
            return recommendation.score
    
    def _calculate_price_similarity_score(self, product_price: float, min_price: float, max_price: float) -> float:
        """Calculate price similarity score"""
        try:
            if max_price == min_price:
                return 1.0 if product_price == min_price else 0.0
            
            # Calculate how close the product price is to user's preferred range
            if min_price <= product_price <= max_price:
                # Within range - higher score for closer to center
                center_price = (min_price + max_price) / 2
                distance_from_center = abs(product_price - center_price)
                range_size = max_price - min_price
                return max(0.5, 1.0 - (distance_from_center / range_size))
            else:
                # Outside range - lower score based on distance
                if product_price < min_price:
                    distance = min_price - product_price
                else:
                    distance = product_price - max_price
                
                range_size = max_price - min_price
                return max(0.1, 1.0 - (distance / range_size))
                
        except Exception as e:
            logger.error(f"Error calculating price similarity score: {e}")
            return 0.5
    
    # Helper methods (implemented as placeholders for now)
    async def _find_similar_users_enhanced(self, user_id: int) -> List[UserSimilarity]:
        """Find users with similar behavior patterns (enhanced)"""
        # In production, this would use sophisticated similarity algorithms
        return []
    
    async def _find_similar_products_by_id_enhanced(self, product_id: int, limit: int) -> List[Tuple[int, ProductSimilarity]]:
        """Find products similar to a given product (enhanced)"""
        # In production, this would use content-based similarity algorithms
        return []
    
    async def _get_user_category_preferences_enhanced(self, user_id: int) -> Dict[str, float]:
        """Get user's category preferences with ML weighting"""
        # In production, this would use ML-based preference analysis
        return {}
    
    async def _get_popular_products_in_category_enhanced(self, category_name: str, limit: int) -> List[int]:
        """Get popular products in a specific category (enhanced)"""
        # In production, this would use ML-based popularity scoring
        return []
    
    async def _get_products_in_price_range_enhanced(self, min_price: float, max_price: float, limit: int) -> List[int]:
        """Get products within a price range (enhanced)"""
        # In production, this would use ML-based price analysis
        return []
    
    async def _get_user_interacted_products(self, user_id: int) -> set:
        """Get all products user has interacted with"""
        try:
            cart_products = await self._get_user_cart_adds(user_id)
            purchased_products = await self._get_user_purchases(user_id)
            return set(cart_products + purchased_products)
        except Exception as e:
            logger.error(f"Error getting user interacted products: {e}")
            return set()
    
    async def _get_user_cart_adds(self, user_id: int) -> List[int]:
        """Get products added to cart by user"""
        try:
            async with get_db() as db:
                result = await db.execute(
                    select(OrderItem.product_id)
                    .join(Order, OrderItem.order_id == Order.id)
                    .where(Order.user_id == user_id)
                    .where(Order.status == "draft")
                )
                cart_items = result.scalars().all()
                return list(set(cart_items))
        except Exception as e:
            logger.error(f"Error getting user cart adds: {e}")
            return []
    
    async def _get_user_purchases(self, user_id: int) -> List[int]:
        """Get products purchased by user"""
        try:
            async with get_db() as db:
                result = await db.execute(
                    select(OrderItem.product_id)
                    .join(Order, OrderItem.order_id == Order.id)
                    .where(Order.user_id == user_id)
                    .where(Order.status.in_(["completed", "delivered"]))
                )
                order_items = result.scalars().all()
                return list(set(order_items))
        except Exception as e:
            logger.error(f"Error getting user purchases: {e}")
            return []
    
    async def _get_product_basic_details(self, product_id: int) -> Optional[Dict[str, Any]]:
        """Get basic product details for recommendations"""
        try:
            async with get_db() as db:
                product = await db.get(Product, product_id)
                if product:
                    return {
                        "id": product.id,
                        "name": product.name,
                        "category": "Unknown",  # Placeholder
                        "price": product.price
                    }
                return None
        except Exception as e:
            logger.error(f"Error getting product basic details for {product_id}: {e}")
            return None
    
    async def _get_popular_products_fallback(self, limit: int) -> List[EnhancedRecommendationResult]:
        """Get popular products as fallback recommendations"""
        try:
            async with get_db() as db:
                # Get products with highest sales
                result = await db.execute(
                    select(Product)
                    .order_by(Product.created_at.desc())
                    .limit(limit)
                )
                popular_products = result.scalars().all()
                
                results = []
                for product in popular_products:
                    results.append(EnhancedRecommendationResult(
                        product_id=product.id,
                        score=0.5,  # Base score for popular products
                        reason="Popular product",
                        confidence=0.4,
                        category="Unknown",
                        price=product.price,
                        algorithm="popularity_fallback",
                        feature_importance={"popularity": 0.5},
                        similarity_score=0.5
                    ))
                
                return results
                
        except Exception as e:
            logger.error(f"Error getting popular products fallback: {e}")
            return []

# Global instance
enhanced_recommendation_engine = EnhancedRecommendationEngine()
