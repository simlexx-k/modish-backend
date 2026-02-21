"""
Tests for Demand Forecasting System
Tests all forecasting algorithms, seasonal analysis, and inventory optimization
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from app.core.demand_forecasting import (
    DemandForecastingEngine,
    DemandForecast,
    SeasonalTrend,
    InventoryRecommendation
)
from app.core.ml_infrastructure import FeatureVector, PredictionResult


class TestDemandForecastingEngine:
    """Test suite for Demand Forecasting Engine"""
    
    @pytest.fixture
    def engine(self):
        """Create a fresh demand forecasting engine instance"""
        return DemandForecastingEngine()
    
    @pytest.fixture
    def mock_historical_data(self):
        """Mock historical sales data for testing"""
        return [
            {'date': datetime.utcnow() - timedelta(days=i), 'quantity': 10 + i % 5, 'amount': 1000.0, 'order_id': i}
            for i in range(30)
        ]
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session for testing"""
        return AsyncMock()
    
    @pytest.mark.asyncio
    async def test_forecast_product_demand_success(self, engine, mock_historical_data, mock_db_session):
        """Test successful product demand forecasting"""
        with patch.object(engine, '_get_product_sales_history') as mock_history, \
             patch.object(engine, '_calculate_base_demand_forecast') as mock_base, \
             patch.object(engine, '_calculate_seasonality_factor') as mock_season, \
             patch.object(engine, '_calculate_trend_factor') as mock_trend, \
             patch.object(engine, '_get_external_factors') as mock_external, \
             patch.object(engine, '_calculate_confidence_interval') as mock_confidence:
            
            mock_history.return_value = mock_historical_data
            mock_base.return_value = 300.0
            mock_season.return_value = 1.2
            mock_trend.return_value = 1.1
            mock_external.return_value = {'holiday_effect': 1.1}
            mock_confidence.return_value = (250.0, 400.0)
            
            result = await engine.forecast_product_demand(
                product_id=1, horizon_days=30, include_seasonality=True, include_external_factors=True
            )
            
            assert isinstance(result, DemandForecast)
            assert result.product_id == 1
            assert result.forecast_horizon == 30
            assert result.predicted_demand > 0
            assert result.seasonality_factor == 1.2
            assert result.trend_factor == 1.1
            assert 'holiday_effect' in result.external_factors
    
    @pytest.mark.asyncio
    async def test_forecast_product_demand_insufficient_data(self, engine, mock_db_session):
        """Test demand forecasting with insufficient data"""
        with patch.object(engine, '_get_product_sales_history') as mock_history, \
             patch.object(engine, '_forecast_from_category_level') as mock_category:
            
            mock_history.return_value = [{'date': datetime.utcnow(), 'quantity': 5, 'amount': 1000.0, 'order_id': 1}]
            mock_category.return_value = MagicMock(
                product_id=1, forecast_horizon=30, predicted_demand=100.0,
                confidence_interval=(50.0, 150.0), seasonality_factor=1.0,
                trend_factor=1.0, external_factors={}, model_version='1.0.0-category-fallback',
                last_updated=datetime.utcnow()
            )
            
            result = await engine.forecast_product_demand(product_id=1, horizon_days=30)
            
            assert isinstance(result, MagicMock)
            mock_category.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_forecast_category_demand(self, engine, mock_db_session):
        """Test category demand forecasting"""
        with patch.object(engine, '_get_category_products') as mock_products, \
             patch.object(engine, 'forecast_product_demand') as mock_forecast:
            
            mock_products.return_value = [MagicMock(id=1), MagicMock(id=2)]
            mock_forecast.side_effect = [
                MagicMock(product_id=1, predicted_demand=100.0),
                MagicMock(product_id=2, predicted_demand=150.0)
            ]
            
            result = await engine.forecast_category_demand(category_id=1, horizon_days=30)
            
            assert len(result) == 2
            assert result[0].product_id == 1
            assert result[1].product_id == 2
    
    @pytest.mark.asyncio
    async def test_analyze_seasonal_trends(self, engine, mock_db_session):
        """Test seasonal trends analysis"""
        with patch.object(engine, '_get_product_sales_history') as mock_history:
            # Create mock data spanning multiple years with daily granularity
            mock_data = []
            for year in [2023, 2024]:
                for month in range(1, 13):
                    for day in range(1, 29, 1):  # Daily data points
                        mock_data.append({
                            'date': datetime(year, month, day),
                            'quantity': 10 + month % 5 + day % 3,
                            'amount': 1000.0,
                            'order_id': len(mock_data)
                        })
            
            # Ensure we have enough data points (at least 365)
            
            mock_history.return_value = mock_data
            
            result = await engine.analyze_seasonal_trends(entity_id=1, entity_type='product', years_back=2)
            
            assert len(result) > 0
            assert all(isinstance(trend, SeasonalTrend) for trend in result)
            assert all(trend.season in ['spring', 'summer', 'autumn', 'winter'] for trend in result)
    
    @pytest.mark.asyncio
    async def test_generate_inventory_recommendations(self, engine, mock_db_session):
        """Test inventory optimization recommendations"""
        with patch.object(engine, 'forecast_product_demand') as mock_forecast, \
             patch.object(engine, '_get_product_sales_history') as mock_history, \
             patch.object(engine, '_calculate_demand_variability') as mock_variability, \
             patch.object(engine, '_calculate_safety_stock') as mock_safety, \
             patch.object(engine, '_calculate_stockout_risk') as mock_stockout, \
             patch.object(engine, '_calculate_overstock_risk') as mock_overstock:
            
            mock_forecast.return_value = MagicMock(predicted_demand=100.0)
            mock_history.return_value = [{'quantity': 10 + i % 5} for i in range(30)]
            mock_variability.return_value = 0.3
            mock_safety.return_value = 15
            mock_stockout.return_value = 0.2
            mock_overstock.return_value = 0.1
            
            result = await engine.generate_inventory_recommendations(
                product_id=1, current_stock=50, lead_time_days=7
            )
            
            assert isinstance(result, InventoryRecommendation)
            assert result.product_id == 1
            assert result.current_stock == 50
            assert result.recommended_stock > 0
            assert result.safety_stock == 15
            assert result.stockout_risk == 0.2
            assert result.overstock_risk == 0.1
    
    @pytest.mark.asyncio
    async def test_calculate_base_demand_forecast(self, engine, mock_historical_data):
        """Test base demand forecast calculation"""
        result = await engine._calculate_base_demand_forecast(mock_historical_data, horizon_days=30)
        
        assert isinstance(result, float)
        assert result > 0
        # Should be approximately daily average * horizon
        daily_avg = sum(d['quantity'] for d in mock_historical_data) / len(mock_historical_data)
        expected = daily_avg * 30
        assert abs(result - expected) < expected * 0.5  # Allow some variance
    
    @pytest.mark.asyncio
    async def test_calculate_seasonality_factor(self, engine):
        """Test seasonality factor calculation"""
        with patch.object(engine, 'analyze_seasonal_trends') as mock_trends:
            mock_trends.return_value = [
                SeasonalTrend(
                    entity_id=1, entity_type='product', season='summer', year=2024,
                    demand_multiplier=1.2, confidence=0.7, trend_direction='stable',
                    peak_week=None
                )
            ]
            
            result = await engine._calculate_seasonality_factor(product_id=1, horizon_days=30)
            
            assert isinstance(result, float)
            assert result > 0
    
    @pytest.mark.asyncio
    async def test_calculate_trend_factor(self, engine, mock_historical_data):
        """Test trend factor calculation"""
        result = await engine._calculate_trend_factor(mock_historical_data, horizon_days=30)
        
        assert isinstance(result, float)
        assert 0.1 <= result <= 3.0  # Within expected bounds
    
    @pytest.mark.asyncio
    async def test_get_external_factors(self, engine, mock_db_session):
        """Test external factors retrieval"""
        with patch.object(engine, '_get_holiday_multiplier') as mock_holiday, \
             patch.object(engine, '_get_promotional_multiplier') as mock_promo, \
             patch('app.core.demand_forecasting.get_db') as mock_get_db:
            
            mock_holiday.return_value = 1.1
            mock_promo.return_value = 1.2
            
            # Mock database session
            mock_session = AsyncMock()
            mock_session.get.return_value = MagicMock(id=1, name="Test Product")
            mock_get_db.return_value.__aenter__.return_value = mock_session
            
            result = await engine._get_external_factors(product_id=1, horizon_days=30)
            
            assert isinstance(result, dict)
            assert 'holiday_effect' in result
            assert 'promotional_effect' in result
            assert 'competitor_activity' in result
            assert 'economic_conditions' in result
    
    def test_calculate_external_multiplier(self, engine):
        """Test external factor multiplier calculation"""
        external_factors = {
            'holiday_effect': 1.2,
            'promotional_effect': 0.9,
            'competitor_activity': 1.0,
            'economic_conditions': 1.1
        }
        
        result = engine._calculate_external_multiplier(external_factors)
        
        assert isinstance(result, float)
        assert result > 0
        # Should be weighted average of factors
        assert 0.9 <= result <= 1.2
    
    def test_calculate_confidence_interval(self, engine, mock_historical_data):
        """Test confidence interval calculation"""
        forecast = 300.0
        
        result = engine._calculate_confidence_interval(forecast, mock_historical_data, horizon_days=30)
        
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert result[0] < result[1]  # Lower bound < upper bound
        assert result[0] > 0  # Lower bound should be positive
    
    def test_filter_data_by_season(self, engine):
        """Test data filtering by season"""
        data = [
            {'date': datetime(2024, 3, 15), 'quantity': 10},  # Spring
            {'date': datetime(2024, 6, 15), 'quantity': 15},  # Summer
            {'date': datetime(2024, 9, 15), 'quantity': 12},  # Autumn
            {'date': datetime(2024, 12, 15), 'quantity': 8}   # Winter
        ]
        
        spring_data = engine._filter_data_by_season(data, 2024, 'spring')
        summer_data = engine._filter_data_by_season(data, 2024, 'summer')
        
        assert len(spring_data) == 1
        assert spring_data[0]['date'].month == 3
        assert len(summer_data) == 1
        assert summer_data[0]['date'].month == 6
    
    def test_get_current_season(self, engine):
        """Test current season determination"""
        # Test different months
        assert engine._get_current_season(datetime(2024, 3, 15)) == 'spring'
        assert engine._get_current_season(datetime(2024, 6, 15)) == 'summer'
        assert engine._get_current_season(datetime(2024, 9, 15)) == 'autumn'
        assert engine._get_current_season(datetime(2024, 12, 15)) == 'winter'
    
    def test_determine_trend_direction(self, engine):
        """Test trend direction determination"""
        # Increasing trend
        increasing_data = [
            {'date': datetime(2024, 1, 1), 'quantity': 10},
            {'date': datetime(2024, 1, 2), 'quantity': 15}
        ]
        assert engine._determine_trend_direction(increasing_data) == 'increasing'
        
        # Decreasing trend
        decreasing_data = [
            {'date': datetime(2024, 1, 1), 'quantity': 15},
            {'date': datetime(2024, 1, 2), 'quantity': 10}
        ]
        assert engine._determine_trend_direction(decreasing_data) == 'decreasing'
        
        # Stable trend
        stable_data = [
            {'date': datetime(2024, 1, 1), 'quantity': 10},
            {'date': datetime(2024, 1, 2), 'quantity': 10}
        ]
        assert engine._determine_trend_direction(stable_data) == 'stable'
    
    def test_find_peak_week(self, engine):
        """Test peak week finding"""
        data = [
            {'date': datetime(2024, 1, 1), 'quantity': 10},  # Week 1
            {'date': datetime(2024, 1, 8), 'quantity': 20},  # Week 2 (peak)
            {'date': datetime(2024, 1, 15), 'quantity': 15}, # Week 3
        ]
        
        peak_week = engine._find_peak_week(data)
        
        assert isinstance(peak_week, int)
        assert peak_week > 0
    
    def test_get_holiday_multiplier(self, engine):
        """Test holiday multiplier calculation"""
        # Test Christmas
        christmas_multiplier = engine._get_holiday_multiplier(horizon_days=30)
        assert isinstance(christmas_multiplier, float)
        assert christmas_multiplier >= 1.0
    
    @pytest.mark.asyncio
    async def test_get_promotional_multiplier(self, engine):
        """Test promotional multiplier calculation"""
        result = await engine._get_promotional_multiplier(product_id=1, horizon_days=30)
        
        assert isinstance(result, float)
        assert result == 1.0  # Default value for now
    
    def test_get_external_factor_weight(self, engine):
        """Test external factor weight retrieval"""
        weights = {
            'holiday_effect': 0.4,
            'promotional_effect': 0.3,
            'competitor_activity': 0.2,
            'economic_conditions': 0.1
        }
        
        for factor, expected_weight in weights.items():
            weight = engine._get_external_factor_weight(factor)
            assert weight == expected_weight
        
        # Test unknown factor
        unknown_weight = engine._get_external_factor_weight('unknown_factor')
        assert unknown_weight == 0.1  # Default weight
    
    def test_calculate_demand_variability(self, engine):
        """Test demand variability calculation"""
        data = [{'quantity': 10}, {'quantity': 15}, {'quantity': 12}, {'quantity': 18}]
        
        variability = engine._calculate_demand_variability(data)
        
        assert isinstance(variability, float)
        assert variability >= 0.0
    
    def test_calculate_safety_stock(self, engine):
        """Test safety stock calculation"""
        predicted_demand = 100.0
        demand_variability = 0.3
        
        safety_stock = engine._calculate_safety_stock(predicted_demand, demand_variability)
        
        assert isinstance(safety_stock, int)
        assert safety_stock >= 0
        # Should be approximately: 100 * 0.3 * 1.65 = 49.5
        assert abs(safety_stock - 50) < 10
    
    def test_calculate_stockout_risk(self, engine):
        """Test stockout risk calculation"""
        # Test different stock levels
        assert engine._calculate_stockout_risk(0, 50) == 1.0  # No stock = 100% risk
        assert engine._calculate_stockout_risk(25, 50) == 0.8  # Below reorder point = high risk
        assert engine._calculate_stockout_risk(75, 50) == 0.4  # Well above reorder point = low risk
    
    def test_calculate_overstock_risk(self, engine):
        """Test overstock risk calculation"""
        # Test different stock levels
        assert engine._calculate_overstock_risk(50, 100) == 0.1  # Below recommended = low risk
        assert engine._calculate_overstock_risk(150, 100) == 0.3  # 1.5x recommended = moderate risk
        assert engine._calculate_overstock_risk(250, 100) == 0.9  # 2.5x recommended = high risk


class TestDemandForecast:
    """Test suite for DemandForecast dataclass"""
    
    def test_demand_forecast_creation(self):
        """Test creating DemandForecast instance"""
        forecast = DemandForecast(
            product_id=1,
            forecast_date=datetime.utcnow(),
            forecast_horizon=30,
            predicted_demand=300.0,
            confidence_interval=(250.0, 400.0),
            seasonality_factor=1.2,
            trend_factor=1.1,
            external_factors={'holiday_effect': 1.1},
            model_version='1.0.0',
            last_updated=datetime.utcnow()
        )
        
        assert forecast.product_id == 1
        assert forecast.forecast_horizon == 30
        assert forecast.predicted_demand == 300.0
        assert forecast.confidence_interval == (250.0, 400.0)
        assert forecast.seasonality_factor == 1.2
        assert forecast.trend_factor == 1.1
        assert forecast.external_factors['holiday_effect'] == 1.1
        assert forecast.model_version == '1.0.0'


class TestSeasonalTrend:
    """Test suite for SeasonalTrend dataclass"""
    
    def test_seasonal_trend_creation(self):
        """Test creating SeasonalTrend instance"""
        trend = SeasonalTrend(
            entity_id=1,
            entity_type='product',
            season='summer',
            year=2024,
            demand_multiplier=1.2,
            confidence=0.7,
            trend_direction='increasing',
            peak_week=25
        )
        
        assert trend.entity_id == 1
        assert trend.entity_type == 'product'
        assert trend.season == 'summer'
        assert trend.year == 2024
        assert trend.demand_multiplier == 1.2
        assert trend.confidence == 0.7
        assert trend.trend_direction == 'increasing'
        assert trend.peak_week == 25


class TestInventoryRecommendation:
    """Test suite for InventoryRecommendation dataclass"""
    
    def test_inventory_recommendation_creation(self):
        """Test creating InventoryRecommendation instance"""
        recommendation = InventoryRecommendation(
            product_id=1,
            current_stock=50,
            recommended_stock=100,
            reorder_point=30,
            safety_stock=15,
            lead_time_days=7,
            demand_variability=0.3,
            stockout_risk=0.2,
            overstock_risk=0.1,
            recommendation_type='restock'
        )
        
        assert recommendation.product_id == 1
        assert recommendation.current_stock == 50
        assert recommendation.recommended_stock == 100
        assert recommendation.reorder_point == 30
        assert recommendation.safety_stock == 15
        assert recommendation.lead_time_days == 7
        assert recommendation.demand_variability == 0.3
        assert recommendation.stockout_risk == 0.2
        assert recommendation.overstock_risk == 0.1
        assert recommendation.recommendation_type == 'restock'


if __name__ == "__main__":
    pytest.main([__file__])
