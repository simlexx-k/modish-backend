"""
Demand Forecasting System for Modish Mix Store Backend
Provides ML-based demand forecasting for products, seasonal trend analysis,
and inventory optimization recommendations.
"""

import asyncio
import json
import time
import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Union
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
from app.models.product import Product
from app.models.product_variants import ProductVariant
from app.models.order import Order, OrderItem
# from app.models.category import Category  # Category model not yet implemented
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class DemandForecast:
    """Demand forecast for a product"""
    product_id: int
    forecast_date: datetime
    forecast_horizon: int  # Days ahead
    predicted_demand: float
    confidence_interval: Tuple[float, float]
    seasonality_factor: float
    trend_factor: float
    external_factors: Dict[str, float]
    model_version: str
    last_updated: datetime

@dataclass
class SeasonalTrend:
    """Seasonal trend analysis for a product or category"""
    entity_id: Union[int, str]  # Product ID or Category ID
    entity_type: str  # 'product' or 'category'
    season: str  # 'spring', 'summer', 'autumn', 'winter'
    year: int
    demand_multiplier: float
    confidence: float
    trend_direction: str  # 'increasing', 'decreasing', 'stable'
    peak_week: Optional[int]  # Week number of peak demand

@dataclass
class InventoryRecommendation:
    """Inventory optimization recommendation"""
    product_id: int
    current_stock: int
    recommended_stock: int
    reorder_point: int
    safety_stock: int
    lead_time_days: int
    demand_variability: float
    stockout_risk: float
    overstock_risk: float
    recommendation_type: str  # 'restock', 'reduce', 'maintain'

class DemandForecastingEngine:
    """Main demand forecasting engine for products and categories"""
    
    def __init__(self):
        self.forecast_horizons = [7, 14, 30, 90]  # Days ahead
        self.min_data_points = 30  # Minimum data points for forecasting
        self.seasonality_periods = {
            'daily': 7,      # Weekly patterns
            'weekly': 52,    # Yearly patterns
            'monthly': 12    # Yearly patterns
        }
        self.confidence_level = 0.95
        self.trend_smoothing_factor = 0.1
        self.seasonality_weight = 0.4
        self.trend_weight = 0.3
        self.external_weight = 0.3
        
    async def forecast_product_demand(
        self, 
        product_id: int, 
        horizon_days: int = 30,
        include_seasonality: bool = True,
        include_external_factors: bool = True
    ) -> DemandForecast:
        """Forecast demand for a specific product"""
        try:
            # Get historical sales data
            historical_data = await self._get_product_sales_history(product_id, horizon_days * 3)
            
            if len(historical_data) < self.min_data_points:
                # Insufficient data, use category-level forecasting
                return await self._forecast_from_category_level(product_id, horizon_days)
            
            # Calculate base demand forecast
            base_forecast = await self._calculate_base_demand_forecast(historical_data, horizon_days)
            
            # Apply seasonality if requested
            seasonality_factor = 1.0
            if include_seasonality:
                seasonality_factor = await self._calculate_seasonality_factor(product_id, horizon_days)
            
            # Apply trend analysis
            trend_factor = await self._calculate_trend_factor(historical_data, horizon_days)
            
            # Apply external factors if requested
            external_factors = {}
            external_multiplier = 1.0
            if include_external_factors:
                external_factors = await self._get_external_factors(product_id, horizon_days)
                external_multiplier = self._calculate_external_multiplier(external_factors)
            
            # Calculate final forecast
            final_forecast = base_forecast * seasonality_factor * trend_factor * external_multiplier
            
            # Calculate confidence interval
            confidence_interval = self._calculate_confidence_interval(
                final_forecast, historical_data, horizon_days
            )
            
            # Create forecast result
            forecast = DemandForecast(
                product_id=product_id,
                forecast_date=datetime.utcnow(),
                forecast_horizon=horizon_days,
                predicted_demand=final_forecast,
                confidence_interval=confidence_interval,
                seasonality_factor=seasonality_factor,
                trend_factor=trend_factor,
                external_factors=external_factors,
                model_version='1.0.0',
                last_updated=datetime.utcnow()
            )
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'demand_forecasting',
                PredictionResult(
                    prediction=final_forecast,
                    confidence=0.8,
                    model_version='1.0.0',
                    features_used=list(external_factors.keys()),
                    timestamp=datetime.utcnow()
                )
            )
            
            return forecast
            
        except Exception as e:
            logger.error(f"Error forecasting demand for product {product_id}: {e}")
            return await self._get_fallback_forecast(product_id, horizon_days)
    
    async def forecast_category_demand(
        self, 
        category_id: int, 
        horizon_days: int = 30
    ) -> List[DemandForecast]:
        """Forecast demand for all products in a category"""
        try:
            # Get all products in the category
            products = await self._get_category_products(category_id)
            
            forecasts = []
            for product in products:
                try:
                    forecast = await self.forecast_product_demand(product.id, horizon_days)
                    forecasts.append(forecast)
                except Exception as e:
                    logger.error(f"Error forecasting for product {product.id}: {e}")
                    continue
            
            return forecasts
            
        except Exception as e:
            logger.error(f"Error forecasting category demand for {category_id}: {e}")
            return []
    
    async def analyze_seasonal_trends(
        self, 
        entity_id: Union[int, str], 
        entity_type: str = 'product',
        years_back: int = 2
    ) -> List[SeasonalTrend]:
        """Analyze seasonal trends for a product or category"""
        try:
            if entity_type == 'product':
                historical_data = await self._get_product_sales_history(entity_id, 365 * years_back)
            else:
                historical_data = await self._get_category_sales_history(entity_id, 365 * years_back)
            
            if len(historical_data) < 365:  # Need at least 1 year of data
                return []
            
            seasonal_trends = []
            current_year = datetime.utcnow().year
            
            for year in range(current_year - years_back + 1, current_year + 1):
                for season in ['spring', 'summer', 'autumn', 'winter']:
                    season_data = self._filter_data_by_season(historical_data, year, season)
                    
                    if not season_data:
                        continue
                    
                    # Calculate seasonal demand multiplier
                    avg_demand = np.mean([d['quantity'] for d in season_data])
                    overall_avg = np.mean([d['quantity'] for d in historical_data])
                    
                    if overall_avg > 0:
                        demand_multiplier = avg_demand / overall_avg
                    else:
                        demand_multiplier = 1.0
                    
                    # Determine trend direction
                    trend_direction = self._determine_trend_direction(season_data)
                    
                    # Find peak week
                    peak_week = self._find_peak_week(season_data)
                    
                    seasonal_trend = SeasonalTrend(
                        entity_id=entity_id,
                        entity_type=entity_type,
                        season=season,
                        year=year,
                        demand_multiplier=demand_multiplier,
                        confidence=0.7,  # Base confidence
                        trend_direction=trend_direction,
                        peak_week=peak_week
                    )
                    
                    seasonal_trends.append(seasonal_trend)
            
            return seasonal_trends
            
        except Exception as e:
            logger.error(f"Error analyzing seasonal trends for {entity_type} {entity_id}: {e}")
            return []
    
    async def generate_inventory_recommendations(
        self, 
        product_id: int,
        current_stock: int,
        lead_time_days: int = 7
    ) -> InventoryRecommendation:
        """Generate inventory optimization recommendations"""
        try:
            # Get demand forecast
            forecast = await self.forecast_product_demand(product_id, lead_time_days + 30)
            
            # Calculate demand variability
            historical_data = await self._get_product_sales_history(product_id, 90)
            demand_variability = self._calculate_demand_variability(historical_data)
            
            # Calculate safety stock
            safety_stock = self._calculate_safety_stock(forecast.predicted_demand, demand_variability)
            
            # Calculate reorder point
            reorder_point = int(forecast.predicted_demand * lead_time_days / 30) + safety_stock
            
            # Calculate recommended stock
            recommended_stock = int(forecast.predicted_demand * (lead_time_days + 30) / 30) + safety_stock
            
            # Calculate risks
            stockout_risk = self._calculate_stockout_risk(current_stock, reorder_point)
            overstock_risk = self._calculate_overstock_risk(current_stock, recommended_stock)
            
            # Determine recommendation type
            if current_stock <= reorder_point:
                recommendation_type = 'restock'
            elif current_stock > recommended_stock * 1.5:
                recommendation_type = 'reduce'
            else:
                recommendation_type = 'maintain'
            
            return InventoryRecommendation(
                product_id=product_id,
                current_stock=current_stock,
                recommended_stock=recommended_stock,
                reorder_point=reorder_point,
                safety_stock=safety_stock,
                lead_time_days=lead_time_days,
                demand_variability=demand_variability,
                stockout_risk=stockout_risk,
                overstock_risk=overstock_risk,
                recommendation_type=recommendation_type
            )
            
        except Exception as e:
            logger.error(f"Error generating inventory recommendations for product {product_id}: {e}")
            return InventoryRecommendation(
                product_id=product_id,
                current_stock=current_stock,
                recommended_stock=current_stock,
                reorder_point=current_stock,
                safety_stock=0,
                lead_time_days=lead_time_days,
                demand_variability=0.0,
                stockout_risk=0.5,
                overstock_risk=0.5,
                recommendation_type='maintain'
            )
    
    # Helper methods for demand forecasting
    async def _get_product_sales_history(self, product_id: int, days_back: int) -> List[Dict[str, Any]]:
        """Get historical sales data for a product"""
        try:
            async with get_db() as db:
                cutoff_date = datetime.utcnow() - timedelta(days=days_back)
                
                result = await db.execute(
                    select(OrderItem, Order.created_at)
                    .join(Order, OrderItem.order_id == Order.id)
                    .where(OrderItem.product_id == product_id)
                    .where(Order.status.in_(["completed", "delivered"]))
                    .where(Order.created_at >= cutoff_date)
                    .order_by(Order.created_at.desc())
                )
                
                sales_data = []
                for order_item, created_at in result:
                    sales_data.append({
                        'date': created_at,
                        'quantity': order_item.quantity,
                        'amount': float(order_item.total_price),
                        'order_id': order_item.order_id
                    })
                
                return sales_data
                
        except Exception as e:
            logger.error(f"Error getting product sales history: {e}")
            return []
    
    async def _get_category_sales_history(self, category_id: int, days_back: int) -> List[Dict[str, Any]]:
        """Get historical sales data for a category"""
        try:
            async with get_db() as db:
                cutoff_date = datetime.utcnow() - timedelta(days=days_back)
                
                result = await db.execute(
                    select(OrderItem, Order.created_at)
                    .join(Order, OrderItem.order_id == Order.id)
                    .join(Product, OrderItem.product_id == Product.id)
                    .where(Product.category_id == category_id)
                    .where(Order.status.in_(["completed", "delivered"]))
                    .where(Order.created_at >= cutoff_date)
                    .order_by(Order.created_at.desc())
                )
                
                sales_data = []
                for order_item, created_at in result:
                    sales_data.append({
                        'date': created_at,
                        'quantity': order_item.quantity,
                        'amount': float(order_item.total_price),
                        'order_id': order_item.order_id,
                        'product_id': order_item.product_id
                    })
                
                return sales_data
                
        except Exception as e:
            logger.error(f"Error getting category sales history: {e}")
            return []
    
    async def _get_category_products(self, category_id: int) -> List[Product]:
        """Get all products in a category"""
        try:
            async with get_db() as db:
                result = await db.execute(
                    select(Product)
                    .where(Product.category_id == category_id)
                    .where(Product.is_active == True)
                )
                return result.scalars().all()
                
        except Exception as e:
            logger.error(f"Error getting category products: {e}")
            return []
    
    async def _calculate_base_demand_forecast(
        self, 
        historical_data: List[Dict[str, Any]], 
        horizon_days: int
    ) -> float:
        """Calculate base demand forecast using simple moving average"""
        try:
            if not historical_data:
                return 0.0
            
            # Calculate daily average demand
            daily_demands = defaultdict(list)
            for record in historical_data:
                date_key = record['date'].date()
                daily_demands[date_key].append(record['quantity'])
            
            # Calculate average daily demand
            daily_averages = [np.mean(demands) for demands in daily_demands.values()]
            
            if not daily_averages:
                return 0.0
            
            # Use weighted average (more recent data has higher weight)
            weights = np.linspace(0.5, 1.0, len(daily_averages))
            weighted_avg = np.average(daily_averages, weights=weights)
            
            # Project to horizon
            forecast = weighted_avg * horizon_days
            
            return max(0.0, forecast)
            
        except Exception as e:
            logger.error(f"Error calculating base demand forecast: {e}")
            return 0.0
    
    async def _calculate_seasonality_factor(self, product_id: int, horizon_days: int) -> float:
        """Calculate seasonality factor for demand forecasting"""
        try:
            # Get seasonal trends for the product
            seasonal_trends = await self.analyze_seasonal_trends(product_id, 'product', 1)
            
            if not seasonal_trends:
                return 1.0  # No seasonality detected
            
            # Find current season
            current_date = datetime.utcnow()
            current_season = self._get_current_season(current_date)
            
            # Find matching seasonal trend
            matching_trend = None
            for trend in seasonal_trends:
                if trend.season == current_season and trend.year == current_date.year:
                    matching_trend = trend
                    break
            
            if matching_trend:
                return matching_trend.demand_multiplier
            else:
                return 1.0  # Default to no seasonality
                
        except Exception as e:
            logger.error(f"Error calculating seasonality factor: {e}")
            return 1.0
    
    async def _calculate_trend_factor(self, historical_data: List[Dict[str, Any]], horizon_days: int) -> float:
        """Calculate trend factor for demand forecasting"""
        try:
            if len(historical_data) < 7:  # Need at least a week of data
                return 1.0
            
            # Group data by week and calculate weekly totals
            weekly_totals = defaultdict(int)
            for record in historical_data:
                week_start = record['date'] - timedelta(days=record['date'].weekday())
                week_key = week_start.date()
                weekly_totals[week_key] += record['quantity']
            
            if len(weekly_totals) < 2:
                return 1.0
            
            # Calculate trend using linear regression
            weeks = sorted(weekly_totals.keys())
            quantities = [weekly_totals[week] for week in weeks]
            
            if len(quantities) < 2:
                return 1.0
            
            # Simple trend calculation
            if quantities[0] > 0:
                trend_ratio = quantities[-1] / quantities[0]
                trend_factor = 1.0 + (trend_ratio - 1.0) * self.trend_smoothing_factor
            else:
                trend_factor = 1.0
            
            return max(0.1, min(3.0, trend_factor))  # Limit trend factor
            
        except Exception as e:
            logger.error(f"Error calculating trend factor: {e}")
            return 1.0
    
    async def _get_external_factors(self, product_id: int, horizon_days: int) -> Dict[str, float]:
        """Get external factors affecting demand"""
        try:
            external_factors = {}
            
            # Get product details
            async with get_db() as db:
                product = await db.get(Product, product_id)
                if not product:
                    return external_factors
            
            # Check for upcoming holidays (Kenya-specific)
            holiday_multiplier = self._get_holiday_multiplier(horizon_days)
            if holiday_multiplier != 1.0:
                external_factors['holiday_effect'] = holiday_multiplier
            
            # Check for promotional periods
            promo_multiplier = await self._get_promotional_multiplier(product_id, horizon_days)
            if promo_multiplier != 1.0:
                external_factors['promotional_effect'] = promo_multiplier
            
            # Check for competitor activity (placeholder)
            external_factors['competitor_activity'] = 1.0
            
            # Check for economic indicators (placeholder)
            external_factors['economic_conditions'] = 1.0
            
            return external_factors
            
        except Exception as e:
            logger.error(f"Error getting external factors: {e}")
            return {}
    
    def _calculate_external_multiplier(self, external_factors: Dict[str, float]) -> float:
        """Calculate combined external factor multiplier"""
        try:
            if not external_factors:
                return 1.0
            
            # Calculate weighted average of external factors
            total_weight = 0.0
            weighted_sum = 0.0
            
            for factor, value in external_factors.items():
                weight = self._get_external_factor_weight(factor)
                total_weight += weight
                weighted_sum += value * weight
            
            if total_weight > 0:
                return weighted_sum / total_weight
            else:
                return 1.0
                
        except Exception as e:
            logger.error(f"Error calculating external multiplier: {e}")
            return 1.0
    
    def _calculate_confidence_interval(
        self, 
        forecast: float, 
        historical_data: List[Dict[str, Any]], 
        horizon_days: int
    ) -> Tuple[float, float]:
        """Calculate confidence interval for the forecast"""
        try:
            if not historical_data:
                return (forecast * 0.5, forecast * 1.5)
            
            # Calculate historical variability
            quantities = [record['quantity'] for record in historical_data]
            if len(quantities) < 2:
                return (forecast * 0.5, forecast * 1.5)
            
            std_dev = np.std(quantities)
            mean_quantity = np.mean(quantities)
            
            if mean_quantity > 0:
                coefficient_of_variation = std_dev / mean_quantity
            else:
                coefficient_of_variation = 0.5
            
            # Calculate confidence interval
            margin_of_error = forecast * coefficient_of_variation * 1.96  # 95% confidence
            
            lower_bound = max(0.0, forecast - margin_of_error)
            upper_bound = forecast + margin_of_error
            
            return (lower_bound, upper_bound)
            
        except Exception as e:
            logger.error(f"Error calculating confidence interval: {e}")
            return (forecast * 0.5, forecast * 1.5)
    
    # Seasonal analysis helper methods
    def _filter_data_by_season(self, data: List[Dict[str, Any]], year: int, season: str) -> List[Dict[str, Any]]:
        """Filter data by season and year"""
        try:
            season_months = {
                'spring': [3, 4, 5],      # March, April, May
                'summer': [6, 7, 8],      # June, July, August
                'autumn': [9, 10, 11],    # September, October, November
                'winter': [12, 1, 2]      # December, January, February
            }
            
            target_months = season_months.get(season, [])
            if not target_months:
                return []
            
            filtered_data = []
            for record in data:
                record_year = record['date'].year
                record_month = record['date'].month
                
                if record_year == year and record_month in target_months:
                    filtered_data.append(record)
            
            return filtered_data
            
        except Exception as e:
            logger.error(f"Error filtering data by season: {e}")
            return []
    
    def _get_current_season(self, date: datetime) -> str:
        """Get current season based on date"""
        month = date.month
        
        if month in [3, 4, 5]:
            return 'spring'
        elif month in [6, 7, 8]:
            return 'summer'
        elif month in [9, 10, 11]:
            return 'autumn'
        else:
            return 'winter'
    
    def _determine_trend_direction(self, data: List[Dict[str, Any]]) -> str:
        """Determine trend direction from data"""
        try:
            if len(data) < 2:
                return 'stable'
            
            # Sort by date
            sorted_data = sorted(data, key=lambda x: x['date'])
            quantities = [record['quantity'] for record in sorted_data]
            
            # Calculate trend
            if quantities[0] > 0:
                trend_ratio = quantities[-1] / quantities[0]
                if trend_ratio > 1.1:
                    return 'increasing'
                elif trend_ratio < 0.9:
                    return 'decreasing'
                else:
                    return 'stable'
            else:
                return 'stable'
                
        except Exception as e:
            logger.error(f"Error determining trend direction: {e}")
            return 'stable'
    
    def _find_peak_week(self, data: List[Dict[str, Any]]) -> Optional[int]:
        """Find the week with peak demand"""
        try:
            if not data:
                return None
            
            # Group by week
            weekly_totals = defaultdict(int)
            for record in data:
                week_start = record['date'] - timedelta(days=record['date'].weekday())
                week_key = week_start.date()
                weekly_totals[week_key] += record['quantity']
            
            if not weekly_totals:
                return None
            
            # Find peak week
            peak_week_date = max(weekly_totals.keys(), key=lambda x: weekly_totals[x])
            peak_week = peak_week_date.isocalendar()[1]  # ISO week number
            
            return peak_week
            
        except Exception as e:
            logger.error(f"Error finding peak week: {e}")
            return None
    
    # External factors helper methods
    def _get_holiday_multiplier(self, horizon_days: int) -> float:
        """Get holiday effect multiplier"""
        try:
            # Kenya-specific holidays that might affect demand
            # This is a simplified implementation
            current_date = datetime.utcnow()
            
            # Check for upcoming holidays in the horizon
            for i in range(horizon_days):
                check_date = current_date + timedelta(days=i)
                
                # Christmas and New Year (December)
                if check_date.month == 12 and check_date.day in [25, 26, 31]:
                    return 1.5  # 50% increase in demand
                
                # Easter (simplified - March/April)
                if check_date.month in [3, 4] and check_date.day in [15, 16, 17]:
                    return 1.3  # 30% increase in demand
                
                # Independence Day (December 12)
                if check_date.month == 12 and check_date.day == 12:
                    return 1.2  # 20% increase in demand
            
            return 1.0  # No holiday effect
            
        except Exception as e:
            logger.error(f"Error getting holiday multiplier: {e}")
            return 1.0
    
    async def _get_promotional_multiplier(self, product_id: int, horizon_days: int) -> float:
        """Get promotional effect multiplier"""
        try:
            # Placeholder for promotional analysis
            # In production, this would check active promotions, discounts, etc.
            return 1.0
            
        except Exception as e:
            logger.error(f"Error getting promotional multiplier: {e}")
            return 1.0
    
    def _get_external_factor_weight(self, factor: str) -> float:
        """Get weight for external factor"""
        weights = {
            'holiday_effect': 0.4,
            'promotional_effect': 0.3,
            'competitor_activity': 0.2,
            'economic_conditions': 0.1
        }
        return weights.get(factor, 0.1)
    
    # Inventory optimization helper methods
    def _calculate_demand_variability(self, historical_data: List[Dict[str, Any]]) -> float:
        """Calculate demand variability"""
        try:
            if len(historical_data) < 2:
                return 0.5  # Default variability
            
            quantities = [record['quantity'] for record in historical_data]
            mean_quantity = np.mean(quantities)
            
            if mean_quantity > 0:
                return np.std(quantities) / mean_quantity
            else:
                return 0.5
                
        except Exception as e:
            logger.error(f"Error calculating demand variability: {e}")
            return 0.5
    
    def _calculate_safety_stock(self, predicted_demand: float, demand_variability: float) -> int:
        """Calculate safety stock level"""
        try:
            # Safety stock = demand variability * service level factor
            service_level_factor = 1.65  # 95% service level
            safety_stock = predicted_demand * demand_variability * service_level_factor
            
            return max(0, int(safety_stock))
            
        except Exception as e:
            logger.error(f"Error calculating safety stock: {e}")
            return 0
    
    def _calculate_stockout_risk(self, current_stock: int, reorder_point: int) -> float:
        """Calculate stockout risk"""
        try:
            if current_stock <= 0:
                return 1.0  # 100% risk of stockout
            
            if current_stock <= reorder_point:
                return 0.8  # High risk
            elif current_stock <= reorder_point * 1.5:
                return 0.4  # Moderate risk
            else:
                return 0.1  # Low risk
                
        except Exception as e:
            logger.error(f"Error calculating stockout risk: {e}")
            return 0.5
    
    def _calculate_overstock_risk(self, current_stock: int, recommended_stock: int) -> float:
        """Calculate overstock risk"""
        try:
            if current_stock <= recommended_stock:
                return 0.1  # Low risk
            
            overstock_ratio = current_stock / recommended_stock
            
            if overstock_ratio > 2.0:
                return 0.9  # High risk
            elif overstock_ratio > 1.5:
                return 0.6  # Moderate risk
            else:
                return 0.3  # Low risk
                
        except Exception as e:
            logger.error(f"Error calculating overstock risk: {e}")
            return 0.5
    
    # Fallback methods
    async def _forecast_from_category_level(self, product_id: int, horizon_days: int) -> DemandForecast:
        """Fallback forecasting using category-level data"""
        try:
            # Get product's category
            async with get_db() as db:
                product = await db.get(Product, product_id)
                if not product or not product.category_id:
                    return self._get_fallback_forecast(product_id, horizon_days)
                
                # Get category sales history
                category_data = await self._get_category_sales_history(product.category_id, horizon_days * 3)
                
                if len(category_data) < self.min_data_points:
                    return self._get_fallback_forecast(product_id, horizon_days)
                
                # Calculate category-level forecast
                base_forecast = await self._calculate_base_demand_forecast(category_data, horizon_days)
                
                # Apply product-specific adjustments (placeholder)
                product_adjustment = 1.0
                
                final_forecast = base_forecast * product_adjustment
                
                return DemandForecast(
                    product_id=product_id,
                    forecast_date=datetime.utcnow(),
                    forecast_horizon=horizon_days,
                    predicted_demand=final_forecast,
                    confidence_interval=(final_forecast * 0.3, final_forecast * 1.7),
                    seasonality_factor=1.0,
                    trend_factor=1.0,
                    external_factors={},
                    model_version='1.0.0-category-fallback',
                    last_updated=datetime.utcnow()
                )
                
        except Exception as e:
            logger.error(f"Error in category-level forecasting: {e}")
            return self._get_fallback_forecast(product_id, horizon_days)
    
    def _get_fallback_forecast(self, product_id: int, horizon_days: int) -> DemandForecast:
        """Get fallback forecast when all else fails"""
        return DemandForecast(
            product_id=product_id,
            forecast_date=datetime.utcnow(),
            forecast_horizon=horizon_days,
            predicted_demand=10.0,  # Default fallback
            confidence_interval=(5.0, 20.0),
            seasonality_factor=1.0,
            trend_factor=1.0,
            external_factors={},
            model_version='1.0.0-fallback',
            last_updated=datetime.utcnow()
        )

# Global instance
demand_forecasting_engine = DemandForecastingEngine()
