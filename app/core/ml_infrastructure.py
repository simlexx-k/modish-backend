"""
ML Infrastructure for Modish Mix Store Backend
Provides the foundation for all AI/ML features including recommendation engines,
fraud detection, demand forecasting, and customer analytics.
"""

import asyncio
import json
import time
import pickle
from typing import Dict, List, Optional, Tuple, Any, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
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
class MLModelMetadata:
    """Metadata for ML models"""
    model_name: str
    version: str
    created_at: datetime
    last_updated: datetime
    performance_metrics: Dict[str, float]
    training_data_size: int
    model_size_mb: float
    is_active: bool

@dataclass
class FeatureVector:
    """Feature vector for ML models"""
    user_id: int
    features: Dict[str, float]
    timestamp: datetime
    metadata: Dict[str, Any]

@dataclass
class PredictionResult:
    """Result of ML model prediction"""
    prediction: Union[float, int, str, List[float]]
    confidence: float
    model_version: str
    features_used: List[str]
    timestamp: datetime

class MLModelRegistry:
    """Registry for managing ML models and their versions"""
    
    def __init__(self):
        self.models: Dict[str, MLModelMetadata] = {}
        self.model_cache: Dict[str, Any] = {}
        self.cache_ttl = 3600  # 1 hour
        
    async def register_model(self, model_name: str, model_path: str, metadata: Dict[str, Any]) -> bool:
        """Register a new ML model"""
        try:
            # Load model metadata
            model_metadata = MLModelMetadata(
                model_name=model_name,
                version=metadata.get("version", "1.0.0"),
                created_at=datetime.utcnow(),
                last_updated=datetime.utcnow(),
                performance_metrics=metadata.get("performance_metrics", {}),
                training_data_size=metadata.get("training_data_size", 0),
                model_size_mb=metadata.get("model_size_mb", 0.0),
                is_active=True
            )
            
            self.models[model_name] = model_metadata
            logger.info(f"Registered ML model: {model_name} v{model_metadata.version}")
            return True
            
        except Exception as e:
            logger.error(f"Error registering model {model_name}: {e}")
            return False
    
    async def get_model_metadata(self, model_name: str) -> Optional[MLModelMetadata]:
        """Get metadata for a specific model"""
        return self.models.get(model_name)
    
    async def list_models(self) -> List[MLModelMetadata]:
        """List all registered models"""
        return list(self.models.values())
    
    async def deactivate_model(self, model_name: str) -> bool:
        """Deactivate a model"""
        if model_name in self.models:
            self.models[model_name].is_active = False
            self.models[model_name].last_updated = datetime.utcnow()
            logger.info(f"Deactivated model: {model_name}")
            return True
        return False

# Global instances
ml_model_registry = MLModelRegistry()

class FeatureEngineering:
    """Feature engineering for ML models"""
    
    def __init__(self):
        self.feature_cache = {}
        self.cache_ttl = 1800  # 30 minutes
        
    async def create_user_features(self, user_id: int, db: AsyncSession) -> FeatureVector:
        """Create comprehensive feature vector for a user"""
        try:
            features = {}
            
            # User demographics
            user_features = await self._get_user_demographics(user_id, db)
            features.update(user_features)
            
            # Behavioral features
            behavioral_features = await self._get_behavioral_features(user_id, db)
            features.update(behavioral_features)
            
            # Transaction features
            transaction_features = await self._get_transaction_features(user_id, db)
            features.update(transaction_features)
            
            # Preference features
            preference_features = await self._get_preference_features(user_id, db)
            features.update(preference_features)
            
            return FeatureVector(
                user_id=user_id,
                features=features,
                timestamp=datetime.utcnow(),
                metadata={"feature_count": len(features)}
            )
            
        except Exception as e:
            logger.error(f"Error creating user features for {user_id}: {e}")
            return FeatureVector(
                user_id=user_id,
                features={},
                timestamp=datetime.utcnow(),
                metadata={"error": str(e)}
            )
    
    async def create_product_features(self, product_id: int, db: AsyncSession) -> Dict[str, float]:
        """Create feature vector for a product"""
        try:
            features = {}
            
            # Product attributes
            product = await db.get(Product, product_id)
            if product:
                features["price"] = float(product.price)
                features["category_id"] = float(product.category_id) if product.category_id else 0.0
                features["created_days_ago"] = (datetime.utcnow() - product.created_at).days
                
                # Product popularity features
                popularity_features = await self._get_product_popularity_features(product_id, db)
                features.update(popularity_features)
                
                # Category features
                category_features = await self._get_category_features(product.category_id, db)
                features.update(category_features)
            
            return features
            
        except Exception as e:
            logger.error(f"Error creating product features for {product_id}: {e}")
            return {}
    
    async def _get_user_demographics(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user demographic features"""
        try:
            user = await db.get(User, user_id)
            if not user:
                return {}
            
            features = {}
            features["account_age_days"] = (datetime.utcnow() - user.created_at).days
            features["has_phone"] = 1.0 if user.phone else 0.0
            features["has_address"] = 1.0 if user.default_address_id else 0.0
            
            return features
            
        except Exception as e:
            logger.error(f"Error getting user demographics: {e}")
            return {}
    
    async def _get_behavioral_features(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user behavioral features"""
        try:
            features = {}
            
            # Product views
            views_count = await self._get_user_product_views_count(user_id, db)
            features["product_views_count"] = float(views_count)
            
            # Cart interactions
            cart_count = await self._get_user_cart_interactions_count(user_id, db)
            features["cart_interactions_count"] = float(cart_count)
            
            # Purchase history
            purchase_count = await self._get_user_purchases_count(user_id, db)
            features["purchases_count"] = float(purchase_count)
            
            # Review activity
            review_count = await self._get_user_reviews_count(user_id, db)
            features["reviews_count"] = float(review_count)
            
            # Wishlist activity
            wishlist_count = await self._get_user_wishlist_count(user_id, db)
            features["wishlist_count"] = float(wishlist_count)
            
            # Session duration (placeholder)
            features["avg_session_duration"] = 300.0  # 5 minutes default
            
            return features
            
        except Exception as e:
            logger.error(f"Error getting behavioral features: {e}")
            return {}
    
    async def _get_transaction_features(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user transaction features"""
        try:
            features = {}
            
            # Total spent
            total_spent = await self._get_user_total_spent(user_id, db)
            features["total_spent"] = float(total_spent)
            
            # Average order value
            avg_order_value = await self._get_user_avg_order_value(user_id, db)
            features["avg_order_value"] = float(avg_order_value)
            
            # Order frequency
            order_frequency = await self._get_user_order_frequency(user_id, db)
            features["order_frequency"] = float(order_frequency)
            
            # Last purchase days ago
            last_purchase_days = await self._get_user_last_purchase_days(user_id, db)
            features["days_since_last_purchase"] = float(last_purchase_days)
            
            # Payment method preferences
            payment_preferences = await self._get_user_payment_preferences(user_id, db)
            features.update(payment_preferences)
            
            return features
            
        except Exception as e:
            logger.error(f"Error getting transaction features: {e}")
            return {}
    
    async def _get_preference_features(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user preference features"""
        try:
            features = {}
            
            # Category preferences
            category_prefs = await self._get_user_category_preferences(user_id, db)
            features.update(category_prefs)
            
            # Price range preferences
            price_prefs = await self._get_user_price_preferences(user_id, db)
            features.update(price_prefs)
            
            # Brand preferences
            brand_prefs = await self._get_user_brand_preferences(user_id, db)
            features.update(brand_prefs)
            
            return features
            
        except Exception as e:
            logger.error(f"Error getting preference features: {e}")
            return {}
    
    # Helper methods for feature extraction
    async def _get_user_product_views_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of products viewed by user (placeholder)"""
        # In production, this would query a user_activity table
        return 0
    
    async def _get_user_cart_interactions_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of cart interactions"""
        try:
            result = await db.execute(
                select(func.count(OrderItem.id))
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.user_id == user_id)
                .where(Order.status == "draft")
            )
            return result.scalar() or 0
        except Exception as e:
            logger.error(f"Error getting cart interactions count: {e}")
            return 0
    
    async def _get_user_purchases_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of user purchases"""
        try:
            result = await db.execute(
                select(func.count(Order.id))
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            return result.scalar() or 0
        except Exception as e:
            logger.error(f"Error getting purchases count: {e}")
            return 0
    
    async def _get_user_reviews_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of user reviews"""
        try:
            result = await db.execute(
                select(func.count(Review.id))
                .where(Review.user_id == user_id)
            )
            return result.scalar() or 0
        except Exception as e:
            logger.error(f"Error getting reviews count: {e}")
            return 0
    
    async def _get_user_wishlist_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of user wishlist items (placeholder)"""
        # In production, this would query a wishlist table
        return 0
    
    async def _get_user_total_spent(self, user_id: int, db: AsyncSession) -> float:
        """Get total amount spent by user"""
        try:
            result = await db.execute(
                select(func.sum(Order.total_amount))
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            return float(result.scalar() or 0.0)
        except Exception as e:
            logger.error(f"Error getting total spent: {e}")
            return 0.0
    
    async def _get_user_avg_order_value(self, user_id: int, db: AsyncSession) -> float:
        """Get average order value for user"""
        try:
            result = await db.execute(
                select(func.avg(Order.total_amount))
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            return float(result.scalar() or 0.0)
        except Exception as e:
            logger.error(f"Error getting avg order value: {e}")
            return 0.0
    
    async def _get_user_order_frequency(self, user_id: int, db: AsyncSession) -> float:
        """Get user order frequency (orders per month)"""
        try:
            # Get first and last order dates
            result = await db.execute(
                select(
                    func.min(Order.created_at),
                    func.max(Order.created_at),
                    func.count(Order.id)
                )
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            
            row = result.fetchone()
            if row and row[0] and row[1] and row[2]:
                first_order, last_order, order_count = row
                if order_count > 1:
                    days_between = (last_order - first_order).days
                    months_between = days_between / 30.0
                    return float(order_count / months_between)
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error getting order frequency: {e}")
            return 0.0
    
    async def _get_user_last_purchase_days(self, user_id: int, db: AsyncSession) -> int:
        """Get days since last purchase"""
        try:
            result = await db.execute(
                select(func.max(Order.created_at))
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            
            last_purchase = result.scalar()
            if last_purchase:
                return (datetime.utcnow() - last_purchase).days
            return 999  # Large number for users with no purchases
            
        except Exception as e:
            logger.error(f"Error getting last purchase days: {e}")
            return 999
    
    async def _get_user_payment_preferences(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user payment method preferences (placeholder)"""
        # In production, this would analyze payment history
        return {
            "prefers_mpesa": 0.5,
            "prefers_card": 0.3,
            "prefers_cash": 0.2
        }
    
    async def _get_user_category_preferences(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user category preferences"""
        try:
            # Get products user has interacted with
            result = await db.execute(
                select(Product.category_id)
                .join(OrderItem, Product.id == OrderItem.product_id)
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered", "draft"]))
            )
            
            category_ids = result.scalars().all()
            if not category_ids:
                return {}
            
            # Count category occurrences
            category_counts = Counter(category_ids)
            total_interactions = sum(category_counts.values())
            
            # Convert to normalized preferences
            preferences = {}
            for category_id, count in category_counts.items():
                if category_id:
                    preferences[f"category_{category_id}_pref"] = float(count / total_interactions)
            
            return preferences
            
        except Exception as e:
            logger.error(f"Error getting category preferences: {e}")
            return {}
    
    async def _get_user_price_preferences(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user price preferences"""
        try:
            # Get prices of products user has interacted with
            result = await db.execute(
                select(Product.price)
                .join(OrderItem, Product.id == OrderItem.product_id)
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered", "draft"]))
            )
            
            prices = result.scalars().all()
            if not prices:
                return {"avg_price_pref": 0.0, "price_range_pref": 0.0}
            
            prices = [float(p) for p in prices if p]
            if not prices:
                return {"avg_price_pref": 0.0, "price_range_pref": 0.0}
            
            avg_price = np.mean(prices)
            price_range = np.max(prices) - np.min(prices)
            
            return {
                "avg_price_pref": avg_price,
                "price_range_pref": price_range
            }
            
        except Exception as e:
            logger.error(f"Error getting price preferences: {e}")
            return {"avg_price_pref": 0.0, "price_range_pref": 0.0}
    
    async def _get_user_brand_preferences(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get user brand preferences (placeholder)"""
        # In production, this would analyze brand preferences
        return {"brand_loyalty_score": 0.5}
    
    async def _get_product_popularity_features(self, product_id: int, db: AsyncSession) -> Dict[str, float]:
        """Get product popularity features"""
        try:
            features = {}
            
            # Sales count
            result = await db.execute(
                select(func.count(OrderItem.id))
                .where(OrderItem.product_id == product_id)
                .join(Order, OrderItem.order_id == Order.id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            features["sales_count"] = float(result.scalar() or 0)
            
            # View count (placeholder)
            features["view_count"] = 0.0
            
            # Review count
            result = await db.execute(
                select(func.count(Review.id))
                .where(Review.product_id == product_id)
                .where(Review.status == "approved")
            )
            features["review_count"] = float(result.scalar() or 0)
            
            # Average rating
            result = await db.execute(
                select(func.avg(Review.rating))
                .where(Review.product_id == product_id)
                .where(Review.status == "approved")
            )
            features["avg_rating"] = float(result.scalar() or 0.0)
            
            return features
            
        except Exception as e:
            logger.error(f"Error getting product popularity features: {e}")
            return {}
    
    async def _get_category_features(self, category_id: Optional[int], db: AsyncSession) -> Dict[str, float]:
        """Get category features (placeholder)"""
        if not category_id:
            return {"category_popularity": 0.0}
        
        # In production, this would analyze category performance
        return {"category_popularity": 0.5}

# Global instances
feature_engineering = FeatureEngineering()

class ModelPerformanceTracker:
    """Track and monitor ML model performance"""
    
    def __init__(self):
        self.performance_metrics = defaultdict(list)
        self.model_predictions = defaultdict(list)
        
    async def record_prediction(self, model_name: str, prediction: PredictionResult):
        """Record a model prediction for performance tracking"""
        self.model_predictions[model_name].append(prediction)
        
        # Keep only recent predictions (last 1000)
        if len(self.model_predictions[model_name]) > 1000:
            self.model_predictions[model_name] = self.model_predictions[model_name][-1000:]
    
    async def record_actual_outcome(self, model_name: str, prediction_id: str, actual: Any):
        """Record actual outcome for prediction accuracy calculation"""
        # In production, this would store actual outcomes for model evaluation
        pass
    
    async def get_model_performance(self, model_name: str) -> Dict[str, float]:
        """Get performance metrics for a model"""
        predictions = self.model_predictions.get(model_name, [])
        if not predictions:
            return {}
        
        # Calculate basic metrics
        avg_confidence = np.mean([p.confidence for p in predictions])
        prediction_count = len(predictions)
        
        return {
            "avg_confidence": avg_confidence,
            "prediction_count": prediction_count,
            "last_prediction": predictions[-1].timestamp.isoformat() if predictions else None
        }

# Global instances
model_performance_tracker = ModelPerformanceTracker()
