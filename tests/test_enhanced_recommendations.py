"""
Tests for Enhanced Recommendation Engine
Tests all recommendation algorithms and functionality
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta, timezone

from app.core.enhanced_recommendations import (
    EnhancedRecommendationEngine,
    EnhancedRecommendationResult,
    UserSimilarity,
    ProductSimilarity
)
from app.core.ml_infrastructure import FeatureVector, PredictionResult


class TestEnhancedRecommendationEngine:
    """Test suite for Enhanced Recommendation Engine"""
    
    @pytest.fixture
    def engine(self):
        """Create a fresh recommendation engine instance"""
        return EnhancedRecommendationEngine()
    
    @pytest.fixture
    def mock_user_features(self):
        """Mock user features for testing"""
        return FeatureVector(
            user_id=1,
            features={
                'avg_price_pref': 5000.0,
                'category_electronics_pref': 0.8,
                'category_clothing_pref': 0.6,
                'purchases_count': 15
            },
            timestamp=datetime.now(timezone.utc),
            metadata={}
        )
    
    @pytest.fixture
    def sample_recommendations(self):
        """Sample recommendation results for testing"""
        return [
            EnhancedRecommendationResult(
                product_id=1,
                score=0.85,
                reason="Liked by users with similar taste",
                confidence=0.8,
                category="Electronics",
                price=4500.0,
                algorithm="collaborative_filtering",
                feature_importance={"user_similarity": 0.85},
                similarity_score=0.85
            ),
            EnhancedRecommendationResult(
                product_id=2,
                score=0.72,
                reason="Similar to products you've viewed",
                confidence=0.7,
                category="Electronics",
                price=5200.0,
                algorithm="content_based",
                feature_importance={"category_match": 0.8, "price_similarity": 0.6},
                similarity_score=0.72
            )
        ]
    
    @pytest.mark.asyncio
    async def test_get_enhanced_user_recommendations_success(self, engine, mock_user_features):
        """Test successful user recommendation generation"""
        with patch.object(engine, '_enhanced_collaborative_filtering') as mock_cf, \
             patch.object(engine, '_enhanced_content_based_filtering') as mock_cb, \
             patch.object(engine, '_enhanced_category_recommendations') as mock_cat, \
             patch.object(engine, '_enhanced_price_recommendations') as mock_price, \
             patch.object(engine, '_ensemble_ranking') as mock_ensemble:
            
            # Mock return values
            mock_cf.return_value = [MagicMock(product_id=1, score=0.8)]
            mock_cb.return_value = [MagicMock(product_id=2, score=0.7)]
            mock_cat.return_value = [MagicMock(product_id=3, score=0.6)]
            mock_price.return_value = [MagicMock(product_id=4, score=0.5)]
            mock_ensemble.return_value = [MagicMock(product_id=1, score=0.8)]
            
            # Mock feature engineering
            with patch('app.core.enhanced_recommendations.feature_engineering') as mock_fe:
                mock_fe.create_user_features = AsyncMock(return_value=mock_user_features)
                
                result = await engine.get_enhanced_user_recommendations(user_id=1, limit=5)
                
                assert len(result) > 0
                assert all(isinstance(rec, MagicMock) for rec in result)
    
    @pytest.mark.asyncio
    async def test_get_enhanced_user_recommendations_fallback(self, engine):
        """Test fallback to popular products when user has no features"""
        with patch('app.core.enhanced_recommendations.feature_engineering') as mock_fe, \
             patch.object(engine, '_get_popular_products_fallback') as mock_fallback:
            
            mock_fe.create_user_features = AsyncMock(return_value=FeatureVector(
                user_id=1, features={}, timestamp=datetime.now(timezone.utc), metadata={}
            ))
            mock_fallback.return_value = [MagicMock(product_id=1, score=0.5)]
            
            result = await engine.get_enhanced_user_recommendations(user_id=1, limit=5)
            
            assert len(result) > 0
            mock_fallback.assert_called_once_with(5)
    
    @pytest.mark.asyncio
    async def test_get_enhanced_product_recommendations_success(self, engine):
        """Test successful product recommendation generation"""
        with patch('app.core.enhanced_recommendations.feature_engineering') as mock_fe, \
             patch.object(engine, '_find_similar_products_by_id_enhanced') as mock_similar, \
             patch.object(engine, '_get_product_basic_details') as mock_details:
            
            mock_fe.create_product_features = AsyncMock(return_value=FeatureVector(
                user_id=None, features={'color': 'red', 'category': 'electronics'}, 
                timestamp=datetime.now(timezone.utc), metadata={}
            ))
            mock_similar.return_value = [(1, ProductSimilarity(
                product_id=1, similarity_score=0.8, shared_features=['red'], 
                category_match=0.9, price_similarity=0.7
            ))]
            mock_details.return_value = {
                'id': 1, 'name': 'Test Product', 'category': 'Electronics', 'price': 5000.0
            }
            
            result = await engine.get_enhanced_product_recommendations(product_id=1, limit=5)
            
            assert len(result) > 0
            assert all(isinstance(rec, EnhancedRecommendationResult) for rec in result)
    
    @pytest.mark.asyncio
    async def test_get_enhanced_product_recommendations_no_features(self, engine):
        """Test product recommendations when no features available"""
        with patch('app.core.enhanced_recommendations.feature_engineering') as mock_fe:
            mock_fe.create_product_features.return_value = None
            
            result = await engine.get_enhanced_product_recommendations(product_id=1, limit=5)
            
            assert result == []
    
    @pytest.mark.asyncio
    async def test_enhanced_collaborative_filtering(self, engine):
        """Test collaborative filtering algorithm"""
        with patch.object(engine, '_find_similar_users_enhanced') as mock_similar_users, \
             patch.object(engine, '_get_user_purchases') as mock_purchases:
            
            mock_similar_users.return_value = [
                UserSimilarity(user_id=2, similarity_score=0.8, common_interactions=5, shared_categories=[1, 2])
            ]
            mock_purchases.side_effect = lambda uid: [1, 2, 3] if uid == 2 else [1, 2]
            
            with patch.object(engine, '_get_product_basic_details') as mock_details:
                mock_details.return_value = {
                    'id': 3, 'name': 'Test Product', 'category': 'Electronics', 'price': 5000.0
                }
                
                result = await engine._enhanced_collaborative_filtering(user_id=1, limit=5)
                
                assert len(result) > 0
                assert all(isinstance(rec, EnhancedRecommendationResult) for rec in result)
    
    @pytest.mark.asyncio
    async def test_enhanced_content_based_filtering(self, engine):
        """Test content-based filtering algorithm"""
        with patch.object(engine, '_get_user_interacted_products') as mock_interacted, \
             patch.object(engine, '_find_similar_products_by_id_enhanced') as mock_similar:
            
            mock_interacted.return_value = {1, 2, 3}
            mock_similar.return_value = [
                (4, ProductSimilarity(
                    product_id=4, similarity_score=0.8, shared_features=['electronics'], 
                    category_match=0.9, price_similarity=0.7
                ))
            ]
            
            with patch.object(engine, '_get_product_basic_details') as mock_details:
                mock_details.return_value = {
                    'id': 4, 'name': 'Test Product', 'category': 'Electronics', 'price': 5000.0
                }
                
                result = await engine._enhanced_content_based_filtering(user_id=1, limit=5)
                
                assert len(result) > 0
                assert all(isinstance(rec, EnhancedRecommendationResult) for rec in result)
    
    @pytest.mark.asyncio
    async def test_ensemble_ranking(self, engine, sample_recommendations, mock_user_features):
        """Test ensemble ranking algorithm"""
        result = await engine._ensemble_ranking(
            sample_recommendations, mock_user_features, limit=5
        )
        
        assert len(result) > 0
        assert all(isinstance(rec, EnhancedRecommendationResult) for rec in result)
        # Should be sorted by score (descending)
        scores = [rec.score for rec in result]
        assert scores == sorted(scores, reverse=True)
    
    @pytest.mark.asyncio
    async def test_adjust_score_with_user_features(self, engine, mock_user_features):
        """Test score adjustment based on user features"""
        recommendation = EnhancedRecommendationResult(
            product_id=1, score=0.8, reason="Test", confidence=0.8,
            category="Electronics", price=5000.0, algorithm="test",
            feature_importance={}, similarity_score=0.8
        )
        
        adjusted_score = await engine._adjust_score_with_user_features(recommendation, mock_user_features)
        
        assert isinstance(adjusted_score, float)
        assert adjusted_score > 0
    
    def test_calculate_price_similarity_score(self, engine):
        """Test price similarity score calculation"""
        # Test within range
        score = engine._calculate_price_similarity_score(5000.0, 4000.0, 6000.0)
        assert 0.5 <= score <= 1.0
        
        # Test outside range
        score = engine._calculate_price_similarity_score(7000.0, 4000.0, 6000.0)
        assert 0.1 <= score <= 0.5
        
        # Test exact match
        score = engine._calculate_price_similarity_score(5000.0, 5000.0, 5000.0)
        assert score == 1.0
    
    @pytest.mark.asyncio
    async def test_get_popular_products_fallback(self, engine):
        """Test fallback to popular products"""
        with patch('app.core.enhanced_recommendations.get_db') as mock_db:
            mock_session = AsyncMock()
            mock_db.return_value.__aenter__.return_value = mock_session
            
            mock_result = MagicMock()
            mock_result.scalars.return_value.all.return_value = [
                MagicMock(id=1, price=5000.0, created_at=datetime.now(timezone.utc))
            ]
            mock_session.execute.return_value = mock_result
            
            result = await engine._get_popular_products_fallback(limit=5)
            
            assert len(result) > 0
            assert all(isinstance(rec, EnhancedRecommendationResult) for rec in result)
    
    @pytest.mark.asyncio
    async def test_get_user_interacted_products(self, engine):
        """Test getting user interacted products"""
        with patch.object(engine, '_get_user_cart_adds') as mock_cart, \
             patch.object(engine, '_get_user_purchases') as mock_purchases:
            
            mock_cart.return_value = [1, 2]
            mock_purchases.return_value = [3, 4]
            
            result = await engine._get_user_interacted_products(user_id=1)
            
            assert isinstance(result, set)
            assert result == {1, 2, 3, 4}
    
    @pytest.mark.asyncio
    async def test_get_user_cart_adds(self, engine):
        """Test getting user cart additions"""
        with patch('app.core.enhanced_recommendations.get_db') as mock_db:
            mock_session = AsyncMock()
            mock_db.return_value.__aenter__.return_value = mock_session
            
            mock_result = MagicMock()
            mock_result.scalars.return_value.all.return_value = [1, 2, 3]
            mock_session.execute.return_value = mock_result
            
            result = await engine._get_user_cart_adds(user_id=1)
            
            assert isinstance(result, list)
            assert result == [1, 2, 3]
    
    @pytest.mark.asyncio
    async def test_get_user_purchases(self, engine):
        """Test getting user purchases"""
        with patch('app.core.enhanced_recommendations.get_db') as mock_db:
            mock_session = AsyncMock()
            mock_db.return_value.__aenter__.return_value = mock_session
            
            mock_result = MagicMock()
            mock_result.scalars.return_value.all.return_value = [1, 2, 3, 4]
            mock_session.execute.return_value = mock_result
            
            result = await engine._get_user_purchases(user_id=1)
            
            assert isinstance(result, list)
            assert result == [1, 2, 3, 4]
    
    @pytest.mark.asyncio
    async def test_get_product_basic_details(self, engine):
        """Test getting product basic details"""
        with patch('app.core.enhanced_recommendations.get_db') as mock_db:
            mock_session = AsyncMock()
            mock_db.return_value.__aenter__.return_value = mock_session
            
            mock_product = MagicMock()
            mock_product.id = 1
            mock_product.name = "Test Product"
            mock_product.price = 5000.0
            
            mock_session.get.return_value = mock_product
            
            result = await engine._get_product_basic_details(product_id=1)
            
            assert isinstance(result, dict)
            assert result['id'] == 1
            assert result['name'] == "Test Product"
            assert result['price'] == 5000.0
    
    @pytest.mark.asyncio
    async def test_get_product_basic_details_not_found(self, engine):
        """Test getting product details when product not found"""
        with patch('app.core.enhanced_recommendations.get_db') as mock_db:
            mock_session = AsyncMock()
            mock_db.return_value.__aenter__.return_value = mock_session
            
            mock_session.get.return_value = None
            
            result = await engine._get_product_basic_details(product_id=999)
            
            assert result is None


class TestEnhancedRecommendationResult:
    """Test suite for EnhancedRecommendationResult dataclass"""
    
    def test_enhanced_recommendation_result_creation(self):
        """Test creating EnhancedRecommendationResult instance"""
        result = EnhancedRecommendationResult(
            product_id=1,
            score=0.85,
            reason="Test recommendation",
            confidence=0.8,
            category="Electronics",
            price=5000.0,
            algorithm="test",
            feature_importance={"test": 0.5},
            similarity_score=0.85
        )
        
        assert result.product_id == 1
        assert result.score == 0.85
        assert result.reason == "Test recommendation"
        assert result.confidence == 0.8
        assert result.category == "Electronics"
        assert result.price == 5000.0
        assert result.algorithm == "test"
        assert result.feature_importance == {"test": 0.5}
        assert result.similarity_score == 0.85


class TestUserSimilarity:
    """Test suite for UserSimilarity dataclass"""
    
    def test_user_similarity_creation(self):
        """Test creating UserSimilarity instance"""
        similarity = UserSimilarity(
            user_id=2,
            similarity_score=0.8,
            common_interactions=5,
            shared_categories=[1, 2, 3]
        )
        
        assert similarity.user_id == 2
        assert similarity.similarity_score == 0.8
        assert similarity.common_interactions == 5
        assert similarity.shared_categories == [1, 2, 3]


class TestProductSimilarity:
    """Test suite for ProductSimilarity dataclass"""
    
    def test_product_similarity_creation(self):
        """Test creating ProductSimilarity instance"""
        similarity = ProductSimilarity(
            product_id=2,
            similarity_score=0.75,
            shared_features=["electronics", "red"],
            category_match=0.8,
            price_similarity=0.7
        )
        
        assert similarity.product_id == 2
        assert similarity.similarity_score == 0.75
        assert similarity.shared_features == ["electronics", "red"]
        assert similarity.category_match == 0.8
        assert similarity.price_similarity == 0.7


if __name__ == "__main__":
    pytest.main([__file__])
