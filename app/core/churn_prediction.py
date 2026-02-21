"""
Customer Churn Prediction System for Modish Mix Store Backend
Provides ML-based customer churn prediction, behavior analysis,
and retention strategy recommendations.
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
from app.models.review import Review
from app.models.payment import Payment
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class ChurnRiskScore:
    """Churn risk score for a customer"""
    user_id: int
    risk_score: float  # 0.0 (low risk) to 1.0 (high risk)
    risk_level: str  # 'low', 'medium', 'high', 'critical'
    churn_probability: float
    days_to_churn: Optional[int]
    risk_factors: List[str]
    confidence: float
    last_activity: datetime
    retention_score: float
    timestamp: datetime

@dataclass
class CustomerBehavior:
    """Customer behavior analysis data"""
    user_id: int
    total_orders: int
    total_spent: float
    avg_order_value: float
    last_order_date: Optional[datetime]
    days_since_last_order: int
    order_frequency: float  # orders per month
    review_count: int
    avg_rating: float
    payment_methods: List[str]
    delivery_preferences: List[str]
    category_preferences: Dict[str, float]
    price_sensitivity: float
    customer_lifetime_value: float

@dataclass
class RetentionStrategy:
    """Customer retention strategy recommendation"""
    user_id: int
    strategy_type: str  # 'personalized_offers', 'loyalty_program', 're_engagement', 'win_back'
    priority: str  # 'high', 'medium', 'low'
    recommended_actions: List[str]
    expected_impact: float
    cost_estimate: float
    implementation_time: str
    success_metrics: List[str]

class ChurnPredictionEngine:
    """Main customer churn prediction engine"""
    
    def __init__(self):
        self.churn_thresholds = {
            'low': 0.3,
            'medium': 0.6,
            'high': 0.8,
            'critical': 0.95
        }
        self.churn_window_days = 90  # Days of inactivity to consider churned
        self.min_orders_for_analysis = 2
        self.behavior_weights = {
            'order_frequency': 0.25,
            'recency': 0.25,
            'monetary': 0.20,
            'engagement': 0.15,
            'satisfaction': 0.15
        }
        self.retention_strategies = {
            'personalized_offers': {
                'threshold': 0.4,
                'cost': 'low',
                'impact': 'medium'
            },
            'loyalty_program': {
                'threshold': 0.6,
                'cost': 'medium',
                'impact': 'high'
            },
            're_engagement': {
                'threshold': 0.7,
                'cost': 'medium',
                'impact': 'medium'
            },
            'win_back': {
                'threshold': 0.9,
                'cost': 'high',
                'impact': 'high'
            }
        }
        
    async def predict_customer_churn(
        self, 
        user_id: int, 
        db: AsyncSession
    ) -> ChurnRiskScore:
        """Predict churn risk for a specific customer"""
        try:
            # Get customer behavior data
            behavior = await self._analyze_customer_behavior(user_id, db)
            
            if not behavior or behavior.total_orders < self.min_orders_for_analysis:
                return await self._get_new_customer_churn_score(user_id, behavior)
            
            # Calculate churn risk score
            risk_score = await self._calculate_churn_risk_score(behavior, db)
            risk_level = self._get_risk_level(risk_score)
            churn_probability = self._calculate_churn_probability(risk_score)
            days_to_churn = await self._estimate_days_to_churn(behavior, risk_score)
            
            # Identify risk factors
            risk_factors = await self._identify_churn_risk_factors(behavior, db)
            
            # Calculate retention score
            retention_score = 1.0 - risk_score
            
            # Create churn risk score
            churn_score = ChurnRiskScore(
                user_id=user_id,
                risk_score=risk_score,
                risk_level=risk_level,
                churn_probability=churn_probability,
                days_to_churn=days_to_churn,
                risk_factors=risk_factors,
                confidence=0.8,
                last_activity=behavior.last_order_date or datetime.utcnow(),
                retention_score=retention_score,
                timestamp=datetime.utcnow()
            )
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'churn_prediction',
                PredictionResult(
                    prediction=risk_score,
                    confidence=0.8,
                    model_version='1.0.0',
                    features_used=risk_factors,
                    timestamp=datetime.utcnow()
                )
            )
            
            return churn_score
            
        except Exception as e:
            logger.error(f"Error predicting churn for user {user_id}: {e}")
            return await self._get_fallback_churn_score(user_id)
    
    async def get_high_risk_customers(
        self, 
        db: AsyncSession,
        risk_threshold: float = 0.7,
        limit: int = 100
    ) -> List[ChurnRiskScore]:
        """Get list of high-risk customers for churn"""
        try:
            # Get all active customers
            customers = await self._get_active_customers(db)
            
            high_risk_customers = []
            for customer in customers[:limit * 2]:  # Check more to find enough high-risk
                try:
                    churn_score = await self.predict_customer_churn(customer.id, db)
                    if churn_score.risk_score >= risk_threshold:
                        high_risk_customers.append(churn_score)
                        if len(high_risk_customers) >= limit:
                            break
                except Exception as e:
                    logger.error(f"Error predicting churn for customer {customer.id}: {e}")
                    continue
            
            # Sort by risk score (highest first)
            high_risk_customers.sort(key=lambda x: x.risk_score, reverse=True)
            
            return high_risk_customers[:limit]
            
        except Exception as e:
            logger.error(f"Error getting high-risk customers: {e}")
            return []
    
    async def generate_retention_strategies(
        self, 
        user_id: int,
        db: AsyncSession,
        churn_score: Optional[ChurnRiskScore] = None
    ) -> List[RetentionStrategy]:
        """Generate retention strategies for a customer"""
        try:
            if not churn_score:
                churn_score = await self.predict_customer_churn(user_id, db)
            
            strategies = []
            
            # Determine appropriate strategies based on risk level
            if churn_score.risk_score >= self.retention_strategies['win_back']['threshold']:
                strategies.append(await self._create_win_back_strategy(user_id, churn_score, db))
            
            if churn_score.risk_score >= self.retention_strategies['re_engagement']['threshold']:
                strategies.append(await self._create_re_engagement_strategy(user_id, churn_score, db))
            
            if churn_score.risk_score >= self.retention_strategies['loyalty_program']['threshold']:
                strategies.append(await self._create_loyalty_strategy(user_id, churn_score, db))
            
            if churn_score.risk_score >= self.retention_strategies['personalized_offers']['threshold']:
                strategies.append(await self._create_personalized_offers_strategy(user_id, churn_score, db))
            
            return strategies
            
        except Exception as e:
            logger.error(f"Error generating retention strategies for user {user_id}: {e}")
            return []
    
    async def analyze_customer_segment_churn(
        self, 
        segment_criteria: Dict[str, Any],
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Analyze churn patterns for a customer segment"""
        try:
            # Get customers in the segment
            segment_customers = await self._get_customers_by_segment(segment_criteria, db)
            
            if not segment_customers:
                return {
                    'segment_size': 0,
                    'avg_churn_risk': 0.0,
                    'high_risk_count': 0,
                    'churn_trends': {},
                    'recommendations': []
                }
            
            # Calculate segment churn metrics
            churn_scores = []
            high_risk_count = 0
            
            for customer in segment_customers:
                try:
                    churn_score = await self.predict_customer_churn(customer.id, db)
                    churn_scores.append(churn_score)
                    if churn_score.risk_level in ['high', 'critical']:
                        high_risk_count += 1
                except Exception as e:
                    logger.error(f"Error analyzing customer {customer.id}: {e}")
                    continue
            
            if not churn_scores:
                return {
                    'segment_size': len(segment_customers),
                    'avg_churn_risk': 0.0,
                    'high_risk_count': 0,
                    'churn_trends': {},
                    'recommendations': []
                }
            
            # Calculate segment statistics
            avg_churn_risk = np.mean([cs.risk_score for cs in churn_scores])
            risk_distribution = Counter([cs.risk_level for cs in churn_scores])
            
            # Generate segment-level recommendations
            recommendations = await self._generate_segment_recommendations(
                segment_criteria, avg_churn_risk, high_risk_count, db
            )
            
            return {
                'segment_size': len(segment_customers),
                'avg_churn_risk': avg_churn_risk,
                'high_risk_count': high_risk_count,
                'risk_distribution': dict(risk_distribution),
                'churn_trends': await self._analyze_segment_churn_trends(segment_customers, db),
                'recommendations': recommendations
            }
            
        except Exception as e:
            logger.error(f"Error analyzing segment churn: {e}")
            return {}
    
    # Core churn prediction methods
    async def _analyze_customer_behavior(self, user_id: int, db: AsyncSession) -> Optional[CustomerBehavior]:
        """Analyze customer behavior patterns"""
        try:
            # Get order data
            orders_result = await db.execute(
                select(Order)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
                .order_by(Order.created_at.desc())
            )
            orders = orders_result.scalars().all()
            
            if not orders:
                return None
            
            # Get review data
            reviews_result = await db.execute(
                select(Review)
                .where(Review.user_id == user_id)
                .order_by(Review.created_at.desc())
            )
            reviews = reviews_result.scalars().all()
            
            # Get payment data
            payments_result = await db.execute(
                select(Payment)
                .where(Payment.user_id == user_id)
                .where(Payment.status == "completed")
                .order_by(Payment.created_at.desc())
            )
            payments = payments_result.scalars().all()
            
            # Calculate behavior metrics
            total_orders = len(orders)
            total_spent = sum(float(order.total_amount) for order in orders)
            avg_order_value = total_spent / total_orders if total_orders > 0 else 0.0
            
            # Calculate order frequency
            if len(orders) >= 2:
                first_order = min(orders, key=lambda x: x.created_at)
                last_order = max(orders, key=lambda x: x.created_at)
                days_between = (last_order.created_at - first_order.created_at).days
                order_frequency = (total_orders - 1) / max(1, days_between / 30.0)
            else:
                order_frequency = 0.0
            
            # Calculate days since last order
            last_order_date = max(orders, key=lambda x: x.created_at).created_at
            days_since_last_order = (datetime.utcnow() - last_order_date).days
            
            # Calculate review metrics
            review_count = len(reviews)
            avg_rating = np.mean([review.rating for review in reviews]) if reviews else 0.0
            
            # Get payment methods and delivery preferences
            payment_methods = list(set([payment.provider for payment in payments]))
            delivery_preferences = list(set([order.delivery_method for order in orders]))
            
            # Calculate category preferences
            category_preferences = await self._calculate_category_preferences(user_id, db)
            
            # Calculate price sensitivity
            price_sensitivity = await self._calculate_price_sensitivity(orders, db)
            
            # Calculate customer lifetime value
            customer_lifetime_value = await self._calculate_customer_lifetime_value(user_id, db)
            
            return CustomerBehavior(
                user_id=user_id,
                total_orders=total_orders,
                total_spent=total_spent,
                avg_order_value=avg_order_value,
                last_order_date=last_order_date,
                days_since_last_order=days_since_last_order,
                order_frequency=order_frequency,
                review_count=review_count,
                avg_rating=avg_rating,
                payment_methods=payment_methods,
                delivery_preferences=delivery_preferences,
                category_preferences=category_preferences,
                price_sensitivity=price_sensitivity,
                customer_lifetime_value=customer_lifetime_value
            )
            
        except Exception as e:
            logger.error(f"Error analyzing customer behavior for {user_id}: {e}")
            return None
    
    async def _calculate_churn_risk_score(self, behavior: CustomerBehavior, db: AsyncSession) -> float:
        """Calculate churn risk score based on customer behavior"""
        try:
            risk_score = 0.0
            
            # 1. Recency factor (days since last order)
            recency_risk = self._calculate_recency_risk(behavior.days_since_last_order)
            risk_score += recency_risk * self.behavior_weights['recency']
            
            # 2. Frequency factor (order frequency)
            frequency_risk = self._calculate_frequency_risk(behavior.order_frequency)
            risk_score += frequency_risk * self.behavior_weights['order_frequency']
            
            # 3. Monetary factor (spending patterns)
            monetary_risk = self._calculate_monetary_risk(behavior.avg_order_value, behavior.total_spent)
            risk_score += monetary_risk * self.behavior_weights['monetary']
            
            # 4. Engagement factor (reviews, interactions)
            engagement_risk = self._calculate_engagement_risk(behavior.review_count, behavior.avg_rating)
            risk_score += engagement_risk * self.behavior_weights['engagement']
            
            # 5. Satisfaction factor (ratings, complaints)
            satisfaction_risk = self._calculate_satisfaction_risk(behavior.avg_rating, behavior.total_orders)
            risk_score += satisfaction_risk * self.behavior_weights['satisfaction']
            
            # Apply additional risk factors
            additional_risk = await self._calculate_additional_risk_factors(behavior, db)
            risk_score += additional_risk * 0.1  # 10% weight for additional factors
            
            return min(1.0, max(0.0, risk_score))
            
        except Exception as e:
            logger.error(f"Error calculating churn risk score: {e}")
            return 0.5
    
    # Risk calculation helper methods
    def _calculate_recency_risk(self, days_since_last_order: int) -> float:
        """Calculate risk based on recency of last order"""
        if days_since_last_order <= 7:
            return 0.1  # Very low risk
        elif days_since_last_order <= 30:
            return 0.3  # Low risk
        elif days_since_last_order <= 60:
            return 0.5  # Medium risk
        elif days_since_last_order <= 90:
            return 0.7  # High risk
        else:
            return 0.9  # Very high risk
    
    def _calculate_frequency_risk(self, order_frequency: float) -> float:
        """Calculate risk based on order frequency"""
        if order_frequency >= 2.0:  # 2+ orders per month
            return 0.1  # Very low risk
        elif order_frequency >= 1.0:  # 1+ orders per month
            return 0.3  # Low risk
        elif order_frequency >= 0.5:  # 1 order every 2 months
            return 0.5  # Medium risk
        elif order_frequency >= 0.25:  # 1 order every 4 months
            return 0.7  # High risk
        else:
            return 0.9  # Very high risk
    
    def _calculate_monetary_risk(self, avg_order_value: float, total_spent: float) -> float:
        """Calculate risk based on monetary value"""
        # Normalize to KES (Kenya Shillings)
        if avg_order_value >= 10000:  # KES 10,000+
            return 0.1  # Very low risk
        elif avg_order_value >= 5000:  # KES 5,000+
            return 0.3  # Low risk
        elif avg_order_value >= 2000:  # KES 2,000+
            return 0.5  # Medium risk
        elif avg_order_value >= 1000:  # KES 1,000+
            return 0.7  # High risk
        else:
            return 0.9  # Very high risk
    
    def _calculate_engagement_risk(self, review_count: int, avg_rating: float) -> float:
        """Calculate risk based on customer engagement"""
        if review_count >= 5 and avg_rating >= 4.0:
            return 0.1  # Very low risk
        elif review_count >= 3 and avg_rating >= 3.5:
            return 0.3  # Low risk
        elif review_count >= 1 and avg_rating >= 3.0:
            return 0.5  # Medium risk
        elif review_count >= 1:
            return 0.7  # High risk
        else:
            return 0.9  # Very high risk
    
    def _calculate_satisfaction_risk(self, avg_rating: float, total_orders: int) -> float:
        """Calculate risk based on customer satisfaction"""
        if avg_rating >= 4.5:
            return 0.1  # Very low risk
        elif avg_rating >= 4.0:
            return 0.3  # Low risk
        elif avg_rating >= 3.5:
            return 0.5  # Medium risk
        elif avg_rating >= 3.0:
            return 0.7  # High risk
        else:
            return 0.9  # Very high risk
    
    async def _calculate_additional_risk_factors(self, behavior: CustomerBehavior, db: AsyncSession) -> float:
        """Calculate additional risk factors"""
        try:
            additional_risk = 0.0
            
            # Check for failed payments
            failed_payments = await self._get_failed_payment_count(behavior.user_id, db)
            if failed_payments > 2:
                additional_risk += 0.2
            
            # Check for delivery issues
            delivery_issues = await self._get_delivery_issue_count(behavior.user_id, db)
            if delivery_issues > 1:
                additional_risk += 0.15
            
            # Check for customer support interactions
            support_issues = await self._get_support_issue_count(behavior.user_id, db)
            if support_issues > 3:
                additional_risk += 0.1
            
            return min(0.5, additional_risk)
            
        except Exception as e:
            logger.error(f"Error calculating additional risk factors: {e}")
            return 0.0
    
    # Utility methods
    def _get_risk_level(self, risk_score: float) -> str:
        """Get risk level based on risk score"""
        if risk_score >= self.churn_thresholds['critical']:
            return 'critical'
        elif risk_score >= self.churn_thresholds['high']:
            return 'high'
        elif risk_score >= self.churn_thresholds['medium']:
            return 'medium'
        else:
            return 'low'
    
    def _calculate_churn_probability(self, risk_score: float) -> float:
        """Calculate churn probability from risk score"""
        # Convert risk score to probability using sigmoid-like function
        return 1.0 / (1.0 + np.exp(-5 * (risk_score - 0.5)))
    
    async def _estimate_days_to_churn(self, behavior: CustomerBehavior, risk_score: float) -> Optional[int]:
        """Estimate days until customer churns"""
        try:
            if risk_score < 0.3:
                return None  # Low risk, no churn expected
            
            # Base estimation on current behavior patterns
            if behavior.order_frequency > 0:
                # Estimate based on order frequency and risk
                base_days = 90 / behavior.order_frequency  # Normal churn window
                risk_multiplier = 1.0 - risk_score  # Higher risk = shorter time
                estimated_days = int(base_days * risk_multiplier)
                return max(7, min(365, estimated_days))  # Between 1 week and 1 year
            
            return None
            
        except Exception as e:
            logger.error(f"Error estimating days to churn: {e}")
            return None
    
    async def _identify_churn_risk_factors(self, behavior: CustomerBehavior, db: AsyncSession) -> List[str]:
        """Identify specific risk factors for churn"""
        risk_factors = []
        
        # Add risk factors based on behavior analysis
        if behavior.days_since_last_order > 60:
            risk_factors.append('inactive_customer')
        
        if behavior.order_frequency < 0.5:
            risk_factors.append('low_order_frequency')
        
        if behavior.avg_order_value < 2000:
            risk_factors.append('low_order_value')
        
        if behavior.avg_rating < 3.5:
            risk_factors.append('low_satisfaction')
        
        if behavior.review_count < 2:
            risk_factors.append('low_engagement')
        
        # Add more risk factors as needed
        return risk_factors
    
    # Retention strategy methods
    async def _create_personalized_offers_strategy(
        self, 
        user_id: int, 
        churn_score: ChurnRiskScore, 
        db: AsyncSession
    ) -> RetentionStrategy:
        """Create personalized offers retention strategy"""
        return RetentionStrategy(
            user_id=user_id,
            strategy_type='personalized_offers',
            priority='medium',
            recommended_actions=[
                'Send personalized discount based on purchase history',
                'Offer free delivery on next order',
                'Send product recommendations based on preferences'
            ],
            expected_impact=0.3,
            cost_estimate=500.0,  # KES
            implementation_time='1-2 days',
            success_metrics=['order_placement', 'revenue_generated', 'engagement_increase']
        )
    
    async def _create_loyalty_strategy(
        self, 
        user_id: int, 
        churn_score: ChurnRiskScore, 
        db: AsyncSession
    ) -> RetentionStrategy:
        """Create loyalty program retention strategy"""
        return RetentionStrategy(
            user_id=user_id,
            strategy_type='loyalty_program',
            priority='high',
            recommended_actions=[
                'Enroll in VIP loyalty program',
                'Offer exclusive early access to sales',
                'Provide birthday month discounts',
                'Create personalized rewards tiers'
            ],
            expected_impact=0.5,
            cost_estimate=1000.0,  # KES
            implementation_time='3-5 days',
            success_metrics=['loyalty_enrollment', 'repeat_purchases', 'customer_lifetime_value']
        )
    
    async def _create_re_engagement_strategy(
        self, 
        user_id: int, 
        churn_score: ChurnRiskScore, 
        db: AsyncSession
    ) -> RetentionStrategy:
        """Create re-engagement retention strategy"""
        return RetentionStrategy(
            user_id=user_id,
            strategy_type='re_engagement',
            priority='high',
            recommended_actions=[
                'Send personalized re-engagement email series',
                'Offer significant discount on return order',
                'Provide customer support outreach',
                'Create win-back campaign'
            ],
            expected_impact=0.4,
            cost_estimate=1500.0,  # KES
            implementation_time='5-7 days',
            success_metrics=['email_open_rate', 'click_through_rate', 'order_placement']
        )
    
    async def _create_win_back_strategy(
        self, 
        user_id: int, 
        churn_score: ChurnRiskScore, 
        db: AsyncSession
    ) -> RetentionStrategy:
        """Create win-back retention strategy"""
        return RetentionStrategy(
            user_id=user_id,
            strategy_type='win_back',
            priority='critical',
            recommended_actions=[
                'Direct phone call from customer service',
                'Personalized win-back package',
                'Significant discount or free product',
                'Exclusive VIP treatment on return'
            ],
            expected_impact=0.6,
            cost_estimate=3000.0,  # KES
            implementation_time='7-10 days',
            success_metrics=['customer_return', 'order_value', 'long_term_retention']
        )
    
    # Helper methods for additional analysis
    async def _calculate_category_preferences(self, user_id: int, db: AsyncSession) -> Dict[str, float]:
        """Calculate customer's category preferences"""
        try:
            # Placeholder for category preference calculation
            # In production, this would analyze order history by category
            return {'electronics': 0.4, 'clothing': 0.3, 'home': 0.2, 'other': 0.1}
            
        except Exception as e:
            logger.error(f"Error calculating category preferences: {e}")
            return {}
    
    async def _calculate_price_sensitivity(self, orders: List[Order], db: AsyncSession) -> float:
        """Calculate customer's price sensitivity"""
        try:
            if len(orders) < 2:
                return 0.5  # Default sensitivity
            
            # Analyze price variations and customer response
            # Placeholder implementation
            return 0.6  # Medium price sensitivity
            
        except Exception as e:
            logger.error(f"Error calculating price sensitivity: {e}")
            return 0.5
    
    async def _calculate_customer_lifetime_value(self, user_id: int, db: AsyncSession) -> float:
        """Calculate customer lifetime value"""
        try:
            # Get all orders for the customer
            result = await db.execute(
                select(Order)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            orders = result.scalars().all()
            
            if not orders:
                return 0.0
            
            # Calculate total value
            total_value = sum(float(order.total_amount) for order in orders)
            
            # Apply retention multiplier
            retention_multiplier = 1.5  # Placeholder for retention analysis
            clv = total_value * retention_multiplier
            
            return clv
            
        except Exception as e:
            logger.error(f"Error calculating customer lifetime value: {e}")
            return 0.0
    
    # Database helper methods
    async def _get_active_customers(self, db: AsyncSession) -> List[User]:
        """Get list of active customers"""
        try:
            # Get customers with recent orders
            cutoff_date = datetime.utcnow() - timedelta(days=365)
            
            result = await db.execute(
                select(User)
                .join(Order, User.id == Order.user_id)
                .where(Order.created_at >= cutoff_date)
                .where(Order.status.in_(["completed", "delivered"]))
                .distinct()
            )
            
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting active customers: {e}")
            return []
    
    async def _get_customers_by_segment(self, criteria: Dict[str, Any], db: AsyncSession) -> List[User]:
        """Get customers by segment criteria"""
        try:
            # Placeholder for segment-based customer retrieval
            # In production, this would implement complex segmentation logic
            return await self._get_active_customers(db)
            
        except Exception as e:
            logger.error(f"Error getting customers by segment: {e}")
            return []
    
    async def _get_failed_payment_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of failed payments for a user"""
        try:
            result = await db.execute(
                select(func.count(Payment.id))
                .where(Payment.user_id == user_id)
                .where(Payment.status == "failed")
                .where(Payment.created_at >= datetime.utcnow() - timedelta(days=90))
            )
            return result.scalar() or 0
            
        except Exception as e:
            logger.error(f"Error getting failed payment count: {e}")
            return 0
    
    async def _get_delivery_issue_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of delivery issues for a user"""
        try:
            # Placeholder for delivery issue tracking
            # In production, this would check delivery status and complaints
            return 0
            
        except Exception as e:
            logger.error(f"Error getting delivery issue count: {e}")
            return 0
    
    async def _get_support_issue_count(self, user_id: int, db: AsyncSession) -> int:
        """Get count of support issues for a user"""
        try:
            # Placeholder for support issue tracking
            # In production, this would check support tickets and interactions
            return 0
            
        except Exception as e:
            logger.error(f"Error getting support issue count: {e}")
            return 0
    
    async def _analyze_segment_churn_trends(self, customers: List[User], db: AsyncSession) -> Dict[str, Any]:
        """Analyze churn trends for a customer segment"""
        try:
            # Placeholder for trend analysis
            # In production, this would analyze historical churn patterns
            return {
                'trend_direction': 'stable',
                'trend_strength': 0.3,
                'seasonal_patterns': {},
                'predictions': {}
            }
            
        except Exception as e:
            logger.error(f"Error analyzing segment churn trends: {e}")
            return {}
    
    async def _generate_segment_recommendations(
        self, 
        criteria: Dict[str, Any], 
        avg_churn_risk: float, 
        high_risk_count: int, 
        db: AsyncSession
    ) -> List[str]:
        """Generate recommendations for a customer segment"""
        try:
            recommendations = []
            
            if avg_churn_risk > 0.7:
                recommendations.append("Implement immediate retention campaigns")
                recommendations.append("Increase customer support resources")
            
            if high_risk_count > 10:
                recommendations.append("Develop targeted win-back strategies")
                recommendations.append("Review product quality and pricing")
            
            if avg_churn_risk > 0.5:
                recommendations.append("Enhance loyalty program benefits")
                recommendations.append("Improve customer engagement initiatives")
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating segment recommendations: {e}")
            return []
    
    # Fallback methods
    async def _get_new_customer_churn_score(self, user_id: int, behavior: Optional[CustomerBehavior]) -> ChurnRiskScore:
        """Get churn score for new customers"""
        return ChurnRiskScore(
            user_id=user_id,
            risk_score=0.3,  # Moderate risk for new customers
            risk_level='medium',
            churn_probability=0.3,
            days_to_churn=None,
            risk_factors=['new_customer', 'limited_history'],
            confidence=0.5,
            last_activity=datetime.utcnow(),
            retention_score=0.7,
            timestamp=datetime.utcnow()
        )
    
    async def _get_fallback_churn_score(self, user_id: int) -> ChurnRiskScore:
        """Get fallback churn score when analysis fails"""
        return ChurnRiskScore(
            user_id=user_id,
            risk_score=0.5,  # Medium risk on error
            risk_level='medium',
            churn_probability=0.5,
            days_to_churn=None,
            risk_factors=['analysis_error'],
            confidence=0.0,
            last_activity=datetime.utcnow(),
            retention_score=0.5,
            timestamp=datetime.utcnow()
        )

# Global instance
churn_prediction_engine = ChurnPredictionEngine()
