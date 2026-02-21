"""
Kenya-Specific ML Features for Modish Mix Store Backend
Provides ML-based features tailored for the Kenyan market including
M-Pesa fraud detection, local delivery optimization, and market analysis.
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
from app.models.user import User
from app.models.order import Order, OrderItem
from app.models.payment import Payment
from app.models.product import Product
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class MpesaFraudPattern:
    """M-Pesa fraud pattern detection"""
    pattern_id: str
    pattern_type: str  # 'rapid_transactions', 'amount_anomaly', 'time_anomaly', 'location_mismatch'
    risk_score: float
    confidence: float
    description: str
    detected_at: datetime
    affected_transactions: List[int]
    mitigation_recommendations: List[str]

@dataclass
class DeliveryOptimization:
    """Local delivery optimization for Kenya"""
    region_id: str
    region_name: str
    optimal_delivery_times: Dict[str, List[int]]  # day -> hours
    traffic_patterns: Dict[str, float]  # hour -> congestion_level
    delivery_zones: List[Dict[str, Any]]
    estimated_delivery_times: Dict[str, int]  # zone -> minutes
    cost_optimization: Dict[str, float]  # zone -> cost_factor

@dataclass
class KenyaMarketInsight:
    """Kenya-specific market insights"""
    insight_type: str  # 'seasonal_trend', 'regional_preference', 'price_sensitivity', 'cultural_factor'
    region: str
    category: str
    insight_value: float
    confidence: float
    data_points: int
    trend_direction: str  # 'increasing', 'decreasing', 'stable'
    actionable_recommendations: List[str]
    last_updated: datetime

class KenyaMLFeaturesEngine:
    """Main engine for Kenya-specific ML features"""
    
    def __init__(self):
        self.kenya_regions = [
            'nairobi', 'mombasa', 'kisumu', 'nakuru', 'eldoret', 'thika',
            'kakamega', 'kericho', 'kisii', 'nyeri', 'kerugoya', 'muranga'
        ]
        self.mpesa_limits = {
            'daily_limit': 70000,  # KES 70,000
            'transaction_limit': 70000,  # KES 70,000
            'monthly_limit': 500000  # KES 500,000
        }
        self.fraud_patterns = {
            'rapid_transactions': {'threshold': 5, 'time_window': 3600},  # 5 transactions per hour
            'amount_anomaly': {'threshold': 3.0, 'base_amount': 1000},  # 3x average amount
            'time_anomaly': {'suspicious_hours': [1, 2, 3, 4, 5]},  # 1 AM - 5 AM
            'location_mismatch': {'threshold': 0.8}  # 80% location mismatch
        }
        self.delivery_optimization_config = {
            'peak_hours': [7, 8, 9, 17, 18, 19],  # Morning and evening rush
            'traffic_multiplier': 2.0,  # 2x delivery time during peak hours
            'zone_radius_km': 5.0,  # 5km radius for delivery zones
            'base_delivery_time': 30  # 30 minutes base delivery time
        }
        
    async def detect_mpesa_fraud_patterns(
        self, 
        user_id: int, 
        db: AsyncSession
    ) -> List[MpesaFraudPattern]:
        """Detect M-Pesa fraud patterns for a user"""
        try:
            # Get user's M-Pesa transactions
            mpesa_transactions = await self._get_mpesa_transactions(user_id, db)
            
            if not mpesa_transactions:
                return []
            
            fraud_patterns = []
            
            # 1. Detect rapid transactions
            rapid_pattern = await self._detect_rapid_transactions(user_id, mpesa_transactions, db)
            if rapid_pattern:
                fraud_patterns.append(rapid_pattern)
            
            # 2. Detect amount anomalies
            amount_pattern = await self._detect_amount_anomalies(user_id, mpesa_transactions, db)
            if amount_pattern:
                fraud_patterns.append(amount_pattern)
            
            # 3. Detect time anomalies
            time_pattern = await self._detect_time_anomalies(user_id, mpesa_transactions, db)
            if time_pattern:
                fraud_patterns.append(time_pattern)
            
            # 4. Detect location mismatches
            location_pattern = await self._detect_location_mismatches(user_id, mpesa_transactions, db)
            if location_pattern:
                fraud_patterns.append(location_pattern)
            
            # 5. Detect unusual spending patterns
            spending_pattern = await self._detect_unusual_spending_patterns(user_id, mpesa_transactions, db)
            if spending_pattern:
                fraud_patterns.append(spending_pattern)
            
            return fraud_patterns
            
        except Exception as e:
            logger.error(f"Error detecting M-Pesa fraud patterns for user {user_id}: {e}")
            return []
    
    async def optimize_local_delivery(
        self, 
        region: str, 
        delivery_address: str,
        order_time: datetime,
        db: AsyncSession
    ) -> DeliveryOptimization:
        """Optimize local delivery for a specific region"""
        try:
            # Validate region
            if region.lower() not in self.kenya_regions:
                region = 'nairobi'  # Default to Nairobi
            
            # Get region-specific delivery data
            region_data = await self._get_region_delivery_data(region, db)
            
            # Calculate optimal delivery times
            optimal_times = self._calculate_optimal_delivery_times(region, order_time)
            
            # Analyze traffic patterns
            traffic_patterns = await self._analyze_traffic_patterns(region, db)
            
            # Define delivery zones
            delivery_zones = self._define_delivery_zones(region, delivery_address)
            
            # Calculate estimated delivery times
            estimated_times = self._calculate_delivery_times(delivery_zones, traffic_patterns, order_time)
            
            # Optimize costs
            cost_optimization = self._optimize_delivery_costs(delivery_zones, region_data)
            
            return DeliveryOptimization(
                region_id=region.lower(),
                region_name=region.title(),
                optimal_delivery_times=optimal_times,
                traffic_patterns=traffic_patterns,
                delivery_zones=delivery_zones,
                estimated_delivery_times=estimated_times,
                cost_optimization=cost_optimization
            )
            
        except Exception as e:
            logger.error(f"Error optimizing delivery for region {region}: {e}")
            return self._get_fallback_delivery_optimization(region)
    
    async def analyze_kenya_market_insights(
        self, 
        db: AsyncSession,
        region: str = 'nairobi',
        category: Optional[str] = None
    ) -> List[KenyaMarketInsight]:
        """Analyze Kenya-specific market insights"""
        try:
            insights = []
            
            # 1. Seasonal trends analysis
            seasonal_insights = await self._analyze_seasonal_trends(region, category, db)
            insights.extend(seasonal_insights)
            
            # 2. Regional preferences analysis
            preference_insights = await self._analyze_regional_preferences(region, category, db)
            insights.extend(preference_insights)
            
            # 3. Price sensitivity analysis
            price_insights = await self._analyze_price_sensitivity(region, category, db)
            insights.extend(price_insights)
            
            # 4. Cultural factors analysis
            cultural_insights = await self._analyze_cultural_factors(region, category, db)
            insights.extend(cultural_insights)
            
            # 5. Economic indicators analysis
            economic_insights = await self._analyze_economic_indicators(region, category, db)
            insights.extend(economic_insights)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing Kenya market insights for region {region}: {e}")
            return []
    
    async def predict_kenya_market_demand(
        self, 
        product_id: int,
        db: AsyncSession,
        region: str,
        time_horizon: int = 30  # days
    ) -> Dict[str, Any]:
        """Predict market demand for a product in a specific Kenyan region"""
        try:
            # Get product details
            product = await db.get(Product, product_id)
            if not product:
                return {'error': 'Product not found'}
            
            # Get regional sales data
            regional_data = await self._get_regional_sales_data(product_id, region, db)
            
            # Apply Kenya-specific factors
            kenya_factors = await self._get_kenya_specific_factors(product_id, region, db)
            
            # Calculate base demand
            base_demand = await self._calculate_base_demand(regional_data, time_horizon)
            
            # Apply seasonal adjustments
            seasonal_adjustment = await self._calculate_seasonal_adjustment(region, time_horizon, db)
            
            # Apply cultural adjustments
            cultural_adjustment = await self._calculate_cultural_adjustment(region, product_id, db)
            
            # Apply economic adjustments
            economic_adjustment = await self._calculate_economic_adjustment(region, db)
            
            # Calculate final demand
            final_demand = base_demand * seasonal_adjustment * cultural_adjustment * economic_adjustment
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'kenya_market_demand',
                PredictionResult(
                    prediction=final_demand,
                    confidence=0.8,
                    model_version='1.0.0',
                    features_used=list(kenya_factors.keys()),
                    timestamp=datetime.utcnow()
                )
            )
            
            return {
                'product_id': product_id,
                'region': region,
                'time_horizon': time_horizon,
                'predicted_demand': final_demand,
                'base_demand': base_demand,
                'seasonal_adjustment': seasonal_adjustment,
                'cultural_adjustment': cultural_adjustment,
                'economic_adjustment': economic_adjustment,
                'kenya_factors': kenya_factors,
                'confidence': 0.8,
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error predicting Kenya market demand: {e}")
            return {'error': str(e)}
    
    # M-Pesa fraud detection methods
    async def _get_mpesa_transactions(self, user_id: int, db: AsyncSession) -> List[Payment]:
        """Get M-Pesa transactions for a user"""
        try:
            result = await db.execute(
                select(Payment)
                .where(Payment.user_id == user_id)
                .where(Payment.provider == "mpesa")
                .where(Payment.created_at >= datetime.utcnow() - timedelta(days=30))
                .order_by(Payment.created_at.desc())
            )
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting M-Pesa transactions: {e}")
            return []
    
    async def _detect_rapid_transactions(
        self, 
        user_id: int, 
        transactions: List[Payment], 
        db: AsyncSession
    ) -> Optional[MpesaFraudPattern]:
        """Detect rapid M-Pesa transactions"""
        try:
            if len(transactions) < 2:
                return None
            
            # Group transactions by hour
            hourly_transactions = defaultdict(list)
            for transaction in transactions:
                hour = transaction.created_at.hour
                hourly_transactions[hour].append(transaction)
            
            # Check for rapid transactions in any hour
            for hour, hour_transactions in hourly_transactions.items():
                if len(hour_transactions) >= self.fraud_patterns['rapid_transactions']['threshold']:
                    risk_score = min(1.0, len(hour_transactions) / 10.0)  # Normalize to 0-1
                    
                    return MpesaFraudPattern(
                        pattern_id=f"rapid_{user_id}_{int(time.time())}",
                        pattern_type='rapid_transactions',
                        risk_score=risk_score,
                        confidence=0.8,
                        description=f"Detected {len(hour_transactions)} M-Pesa transactions in hour {hour}",
                        detected_at=datetime.utcnow(),
                        affected_transactions=[t.id for t in hour_transactions],
                        mitigation_recommendations=[
                            'Implement transaction rate limiting',
                            'Add additional verification for rapid transactions',
                            'Monitor user behavior patterns'
                        ]
                    )
            
            return None
            
        except Exception as e:
            logger.error(f"Error detecting rapid transactions: {e}")
            return None
    
    async def _detect_amount_anomalies(
        self, 
        user_id: int, 
        transactions: List[Payment], 
        db: AsyncSession
    ) -> Optional[MpesaFraudPattern]:
        """Detect M-Pesa amount anomalies"""
        try:
            if len(transactions) < 3:
                return None
            
            # Calculate average transaction amount
            amounts = [float(t.amount) for t in transactions]
            avg_amount = np.mean(amounts)
            
            # Check for transactions significantly above average
            anomaly_threshold = self.fraud_patterns['amount_anomaly']['threshold']
            base_amount = self.fraud_patterns['amount_anomaly']['base_amount']
            
            anomaly_transactions = []
            for transaction in transactions:
                if float(transaction.amount) > (avg_amount * anomaly_threshold) and float(transaction.amount) > base_amount:
                    anomaly_transactions.append(transaction)
            
            if anomaly_transactions:
                risk_score = min(1.0, len(anomaly_transactions) / len(transactions))
                
                return MpesaFraudPattern(
                    pattern_id=f"amount_{user_id}_{int(time.time())}",
                    pattern_type='amount_anomaly',
                    risk_score=risk_score,
                    confidence=0.7,
                    description=f"Detected {len(anomaly_transactions)} transactions with unusual amounts",
                    detected_at=datetime.utcnow(),
                    affected_transactions=[t.id for t in anomaly_transactions],
                    mitigation_recommendations=[
                        'Implement amount-based fraud detection',
                        'Add manual review for high-value transactions',
                        'Set transaction amount limits'
                    ]
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error detecting amount anomalies: {e}")
            return None
    
    async def _detect_time_anomalies(
        self, 
        user_id: int, 
        transactions: List[Payment], 
        db: AsyncSession
    ) -> Optional[MpesaFraudPattern]:
        """Detect M-Pesa time anomalies"""
        try:
            if not transactions:
                return None
            
            suspicious_hours = self.fraud_patterns['time_anomaly']['suspicious_hours']
            suspicious_transactions = []
            
            for transaction in transactions:
                if transaction.created_at.hour in suspicious_hours:
                    suspicious_transactions.append(transaction)
            
            if suspicious_transactions:
                risk_score = min(1.0, len(suspicious_transactions) / len(transactions))
                
                return MpesaFraudPattern(
                    pattern_id=f"time_{user_id}_{int(time.time())}",
                    pattern_type='time_anomaly',
                    risk_score=risk_score,
                    confidence=0.6,
                    description=f"Detected {len(suspicious_transactions)} transactions at suspicious hours",
                    detected_at=datetime.utcnow(),
                    affected_transactions=[t.id for t in suspicious_transactions],
                    mitigation_recommendations=[
                        'Implement time-based transaction restrictions',
                        'Add verification for late-night transactions',
                        'Monitor unusual activity patterns'
                    ]
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error detecting time anomalies: {e}")
            return None
    
    async def _detect_location_mismatches(
        self, 
        user_id: int, 
        transactions: List[Payment], 
        db: AsyncSession
    ) -> Optional[MpesaFraudPattern]:
        """Detect M-Pesa location mismatches"""
        try:
            # Placeholder for location mismatch detection
            # In production, this would compare transaction location with user's known locations
            
            # For now, return None as this requires additional location data
            return None
            
        except Exception as e:
            logger.error(f"Error detecting location mismatches: {e}")
            return None
    
    async def _detect_unusual_spending_patterns(
        self, 
        user_id: int, 
        transactions: List[Payment], 
        db: AsyncSession
    ) -> Optional[MpesaFraudPattern]:
        """Detect unusual M-Pesa spending patterns"""
        try:
            if len(transactions) < 5:
                return None
            
            # Analyze spending patterns over time
            daily_spending = defaultdict(float)
            for transaction in transactions:
                date_key = transaction.created_at.date()
                daily_spending[date_key] += float(transaction.amount)
            
            # Check for unusual daily spending
            daily_amounts = list(daily_spending.values())
            if len(daily_amounts) < 2:
                return None
            
            avg_daily = np.mean(daily_amounts)
            std_daily = np.std(daily_amounts)
            
            if std_daily > 0:
                # Check for days with spending > 2 standard deviations above mean
                threshold = avg_daily + (2 * std_daily)
                unusual_days = [date for date, amount in daily_spending.items() if amount > threshold]
                
                if unusual_days:
                    risk_score = min(1.0, len(unusual_days) / len(daily_spending))
                    
                    return MpesaFraudPattern(
                        pattern_id=f"spending_{user_id}_{int(time.time())}",
                        pattern_type='unusual_spending',
                        risk_score=risk_score,
                        confidence=0.7,
                        description=f"Detected unusual spending on {len(unusual_days)} days",
                        detected_at=datetime.utcnow(),
                        affected_transactions=[t.id for t in transactions if t.created_at.date() in unusual_days],
                        mitigation_recommendations=[
                            'Implement spending pattern monitoring',
                            'Add alerts for unusual daily spending',
                            'Review transaction patterns'
                        ]
                    )
            
            return None
            
        except Exception as e:
            logger.error(f"Error detecting unusual spending patterns: {e}")
            return None
    
    # Delivery optimization methods
    async def _get_region_delivery_data(self, region: str, db: AsyncSession) -> Dict[str, Any]:
        """Get delivery data for a specific region"""
        try:
            # Placeholder for region-specific delivery data
            # In production, this would fetch historical delivery data, traffic data, etc.
            
            return {
                'avg_delivery_time': 45,  # minutes
                'traffic_congestion': 0.6,  # 0-1 scale
                'delivery_success_rate': 0.95,
                'peak_hours': [7, 8, 9, 17, 18, 19]
            }
            
        except Exception as e:
            logger.error(f"Error getting region delivery data: {e}")
            return {}
    
    def _calculate_optimal_delivery_times(self, region: str, order_time: datetime) -> Dict[str, List[int]]:
        """Calculate optimal delivery times for a region"""
        try:
            # Define optimal delivery windows for each day
            optimal_times = {
                'monday': [10, 11, 12, 14, 15, 16],
                'tuesday': [10, 11, 12, 14, 15, 16],
                'wednesday': [10, 11, 12, 14, 15, 16],
                'thursday': [10, 11, 12, 14, 15, 16],
                'friday': [10, 11, 12, 14, 15, 16],
                'saturday': [9, 10, 11, 12, 13, 14, 15, 16],
                'sunday': [10, 11, 12, 13, 14, 15]
            }
            
            # Adjust for specific regions
            if region.lower() == 'nairobi':
                # Nairobi has more traffic, adjust optimal times
                for day in optimal_times:
                    optimal_times[day] = [hour for hour in optimal_times[day] if hour not in [8, 9, 17, 18]]
            
            return optimal_times
            
        except Exception as e:
            logger.error(f"Error calculating optimal delivery times: {e}")
            return {}
    
    async def _analyze_traffic_patterns(self, region: str, db: AsyncSession) -> Dict[str, float]:
        """Analyze traffic patterns for a region"""
        try:
            # Placeholder for traffic pattern analysis
            # In production, this would use real-time traffic data
            
            traffic_patterns = {}
            for hour in range(24):
                if hour in self.delivery_optimization_config['peak_hours']:
                    traffic_patterns[str(hour)] = 0.8  # High congestion
                elif 6 <= hour <= 22:
                    traffic_patterns[str(hour)] = 0.4  # Medium congestion
                else:
                    traffic_patterns[str(hour)] = 0.1  # Low congestion
            
            return traffic_patterns
            
        except Exception as e:
            logger.error(f"Error analyzing traffic patterns: {e}")
            return {}
    
    def _define_delivery_zones(self, region: str, delivery_address: str) -> List[Dict[str, Any]]:
        """Define delivery zones for a region"""
        try:
            # Placeholder for delivery zone definition
            # In production, this would use geographic data and address parsing
            
            zones = [
                {
                    'zone_id': f"{region}_zone_1",
                    'name': f"{region.title()} Central",
                    'radius_km': 2.0,
                    'base_delivery_time': 20,
                    'cost_factor': 1.0
                },
                {
                    'zone_id': f"{region}_zone_2",
                    'name': f"{region.title()} Suburban",
                    'radius_km': 5.0,
                    'base_delivery_time': 35,
                    'cost_factor': 1.2
                },
                {
                    'zone_id': f"{region}_zone_3",
                    'name': f"{region.title()} Outskirts",
                    'radius_km': 8.0,
                    'base_delivery_time': 50,
                    'cost_factor': 1.5
                }
            ]
            
            return zones
            
        except Exception as e:
            logger.error(f"Error defining delivery zones: {e}")
            return []
    
    def _calculate_delivery_times(
        self, 
        zones: List[Dict[str, Any]], 
        traffic_patterns: Dict[str, float], 
        order_time: datetime
    ) -> Dict[str, int]:
        """Calculate estimated delivery times for zones"""
        try:
            estimated_times = {}
            
            for zone in zones:
                base_time = zone['base_delivery_time']
                
                # Apply traffic multiplier
                hour = order_time.hour
                traffic_level = traffic_patterns.get(str(hour), 0.5)
                traffic_multiplier = 1.0 + (traffic_level * self.delivery_optimization_config['traffic_multiplier'])
                
                # Calculate final delivery time
                final_time = int(base_time * traffic_multiplier)
                estimated_times[zone['zone_id']] = final_time
            
            return estimated_times
            
        except Exception as e:
            logger.error(f"Error calculating delivery times: {e}")
            return {}
    
    def _optimize_delivery_costs(
        self, 
        zones: List[Dict[str, Any]], 
        region_data: Dict[str, Any]
    ) -> Dict[str, float]:
        """Optimize delivery costs for zones"""
        try:
            cost_optimization = {}
            
            for zone in zones:
                base_cost = 100.0  # Base delivery cost in KES
                cost_factor = zone['cost_factor']
                
                # Apply regional adjustments
                if region_data.get('traffic_congestion', 0) > 0.7:
                    cost_factor *= 1.2  # 20% increase for high traffic
                
                # Apply zone-specific optimizations
                if zone['radius_km'] <= 2.0:
                    # Central zone - optimize for volume
                    cost_factor *= 0.9
                elif zone['radius_km'] >= 8.0:
                    # Outskirts - consider batch deliveries
                    cost_factor *= 1.1
                
                final_cost = base_cost * cost_factor
                cost_optimization[zone['zone_id']] = final_cost
            
            return cost_optimization
            
        except Exception as e:
            logger.error(f"Error optimizing delivery costs: {e}")
            return {}
    
    # Market analysis methods
    async def _analyze_seasonal_trends(
        self, 
        region: str, 
        category: Optional[str], 
        db: AsyncSession
    ) -> List[KenyaMarketInsight]:
        """Analyze seasonal trends for a region"""
        try:
            insights = []
            
            # Kenya has two main rainy seasons and two dry seasons
            seasons = {
                'long_rains': [3, 4, 5],      # March-May
                'short_dry': [6, 7, 8],       # June-August
                'short_rains': [10, 11],      # October-November
                'long_dry': [12, 1, 2]       # December-February
            }
            
            for season, months in seasons.items():
                # Placeholder for seasonal analysis
                # In production, this would analyze historical sales data by season
                
                insight = KenyaMarketInsight(
                    insight_type='seasonal_trend',
                    region=region,
                    category=category or 'general',
                    insight_value=0.7,  # Placeholder value
                    confidence=0.6,
                    data_points=100,  # Placeholder
                    trend_direction='stable',
                    actionable_recommendations=[
                        f'Adjust inventory for {season} season',
                        'Plan seasonal promotions',
                        'Optimize pricing strategy'
                    ],
                    last_updated=datetime.utcnow()
                )
                
                insights.append(insight)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing seasonal trends: {e}")
            return []
    
    async def _analyze_regional_preferences(
        self, 
        region: str, 
        category: Optional[str], 
        db: AsyncSession
    ) -> List[KenyaMarketInsight]:
        """Analyze regional preferences for a region"""
        try:
            insights = []
            
            # Placeholder for regional preference analysis
            # In production, this would analyze sales data by region and category
            
            insight = KenyaMarketInsight(
                insight_type='regional_preference',
                region=region,
                category=category or 'general',
                insight_value=0.8,  # Placeholder value
                confidence=0.7,
                data_points=150,  # Placeholder
                trend_direction='stable',
                actionable_recommendations=[
                    'Tailor product selection for regional preferences',
                    'Adjust marketing messages for local culture',
                    'Optimize inventory based on regional demand'
                ],
                last_updated=datetime.utcnow()
            )
            
            insights.append(insight)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing regional preferences: {e}")
            return []
    
    async def _analyze_price_sensitivity(
        self, 
        region: str, 
        category: Optional[str], 
        db: AsyncSession
    ) -> List[KenyaMarketInsight]:
        """Analyze price sensitivity for a region"""
        try:
            insights = []
            
            # Placeholder for price sensitivity analysis
            # In production, this would analyze price elasticity and customer behavior
            
            insight = KenyaMarketInsight(
                insight_type='price_sensitivity',
                region=region,
                category=category or 'general',
                insight_value=0.6,  # Placeholder value
                confidence=0.8,
                data_points=200,  # Placeholder
                trend_direction='stable',
                actionable_recommendations=[
                    'Implement dynamic pricing strategies',
                    'Offer flexible payment options',
                    'Create value-based product bundles'
                ],
                last_updated=datetime.utcnow()
            )
            
            insights.append(insight)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing price sensitivity: {e}")
            return []
    
    async def _analyze_cultural_factors(
        self, 
        region: str, 
        category: Optional[str], 
        db: AsyncSession
    ) -> List[KenyaMarketInsight]:
        """Analyze cultural factors for a region"""
        try:
            insights = []
            
            # Placeholder for cultural factor analysis
            # In production, this would analyze cultural preferences, holidays, etc.
            
            insight = KenyaMarketInsight(
                insight_type='cultural_factor',
                region=region,
                category=category or 'general',
                insight_value=0.9,  # Placeholder value
                confidence=0.7,
                data_points=120,  # Placeholder
                trend_direction='stable',
                actionable_recommendations=[
                    'Align product offerings with cultural preferences',
                    'Plan promotions around local holidays',
                    'Adapt marketing to local cultural norms'
                ],
                last_updated=datetime.utcnow()
            )
            
            insights.append(insight)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing cultural factors: {e}")
            return []
    
    async def _analyze_economic_indicators(
        self, 
        region: str, 
        category: Optional[str], 
        db: AsyncSession
    ) -> List[KenyaMarketInsight]:
        """Analyze economic indicators for a region"""
        try:
            insights = []
            
            # Placeholder for economic indicator analysis
            # In production, this would analyze GDP, inflation, employment, etc.
            
            insight = KenyaMarketInsight(
                insight_type='economic_indicator',
                region=region,
                category=category or 'general',
                insight_value=0.7,  # Placeholder value
                confidence=0.8,
                data_points=80,  # Placeholder
                trend_direction='stable',
                actionable_recommendations=[
                    'Monitor economic trends for pricing strategy',
                    'Adjust inventory based on economic conditions',
                    'Plan for economic fluctuations'
                ],
                last_updated=datetime.utcnow()
            )
            
            insights.append(insight)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing economic indicators: {e}")
            return []
    
    # Market demand prediction methods
    async def _get_regional_sales_data(
        self, 
        product_id: int, 
        region: str, 
        db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """Get regional sales data for a product"""
        try:
            # Placeholder for regional sales data
            # In production, this would fetch actual sales data by region
            
            return [
                {'date': datetime.utcnow() - timedelta(days=i), 'quantity': 10 + i % 5}
                for i in range(30)
            ]
            
        except Exception as e:
            logger.error(f"Error getting regional sales data: {e}")
            return []
    
    async def _get_kenya_specific_factors(
        self, 
        product_id: int, 
        region: str, 
        db: AsyncSession
    ) -> Dict[str, float]:
        """Get Kenya-specific factors affecting demand"""
        try:
            factors = {
                'seasonal_effect': 1.0,
                'cultural_preference': 1.0,
                'economic_condition': 1.0,
                'regional_demand': 1.0,
                'competition_level': 1.0
            }
            
            # Apply region-specific adjustments
            if region.lower() == 'nairobi':
                factors['regional_demand'] = 1.2  # Higher demand in Nairobi
                factors['competition_level'] = 1.3  # Higher competition
            
            return factors
            
        except Exception as e:
            logger.error(f"Error getting Kenya-specific factors: {e}")
            return {}
    
    async def _calculate_base_demand(
        self, 
        regional_data: List[Dict[str, Any]], 
        time_horizon: int
    ) -> float:
        """Calculate base demand from regional data"""
        try:
            if not regional_data:
                return 0.0
            
            # Calculate average daily demand
            daily_demands = [record['quantity'] for record in regional_data]
            avg_daily = np.mean(daily_demands)
            
            # Project to time horizon
            base_demand = avg_daily * time_horizon
            
            return max(0.0, base_demand)
            
        except Exception as e:
            logger.error(f"Error calculating base demand: {e}")
            return 0.0
    
    async def _calculate_seasonal_adjustment(
        self, 
        region: str, 
        time_horizon: int, 
        db: AsyncSession
    ) -> float:
        """Calculate seasonal adjustment factor"""
        try:
            # Placeholder for seasonal adjustment calculation
            # In production, this would use historical seasonal data
            
            return 1.0  # No seasonal adjustment for now
            
        except Exception as e:
            logger.error(f"Error calculating seasonal adjustment: {e}")
            return 1.0
    
    async def _calculate_cultural_adjustment(
        self, 
        region: str, 
        product_id: int, 
        db: AsyncSession
    ) -> float:
        """Calculate cultural adjustment factor"""
        try:
            # Placeholder for cultural adjustment calculation
            # In production, this would analyze cultural preferences
            
            return 1.0  # No cultural adjustment for now
            
        except Exception as e:
            logger.error(f"Error calculating cultural adjustment: {e}")
            return 1.0
    
    async def _calculate_economic_adjustment(self, region: str, db: AsyncSession) -> float:
        """Calculate economic adjustment factor"""
        try:
            # Placeholder for economic adjustment calculation
            # In production, this would use economic indicators
            
            return 1.0  # No economic adjustment for now
            
        except Exception as e:
            logger.error(f"Error calculating economic adjustment: {e}")
            return 1.0
    
    # Fallback methods
    def _get_fallback_delivery_optimization(self, region: str) -> DeliveryOptimization:
        """Get fallback delivery optimization when analysis fails"""
        return DeliveryOptimization(
            region_id=region.lower(),
            region_name=region.title(),
            optimal_delivery_times={},
            traffic_patterns={},
            delivery_zones=[],
            estimated_delivery_times={},
            cost_optimization={}
        )

# Global instance
kenya_ml_features_engine = KenyaMLFeaturesEngine()
