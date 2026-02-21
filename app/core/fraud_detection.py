"""
Fraud Detection System for Modish Mix Store Backend
Provides ML-based fraud detection for transactions, orders, and payment patterns.
Includes Kenya-specific fraud detection for M-Pesa transactions.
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
from app.models.product import Product
from app.models.order import Order, OrderItem
from app.models.payment import Payment
from app.db.database import get_db

logger = get_logger(__name__)

@dataclass
class FraudRiskScore:
    """Fraud risk score for a transaction or order"""
    entity_id: Union[int, str]  # Order ID, Payment ID, or User ID
    entity_type: str  # 'order', 'payment', 'user'
    risk_score: float  # 0.0 (safe) to 1.0 (high risk)
    risk_level: str  # 'low', 'medium', 'high', 'critical'
    risk_factors: List[str]
    confidence: float
    timestamp: datetime
    metadata: Dict[str, Any]

@dataclass
class FraudAlert:
    """Fraud alert for suspicious activity"""
    alert_id: str
    entity_id: Union[int, str]
    entity_type: str
    alert_type: str
    severity: str
    description: str
    risk_score: float
    created_at: datetime
    status: str  # 'new', 'investigating', 'resolved', 'false_positive'
    assigned_to: Optional[str]
    notes: List[str]

@dataclass
class TransactionPattern:
    """Transaction pattern for fraud analysis"""
    user_id: int
    pattern_type: str  # 'normal', 'suspicious', 'fraudulent'
    frequency: float  # transactions per day
    amount_range: Tuple[float, float]
    time_pattern: Dict[str, float]  # hour -> frequency
    location_pattern: Dict[str, float]  # location -> frequency
    device_pattern: Dict[str, float]  # device -> frequency

class FraudDetectionEngine:
    """Main fraud detection engine for transactions and orders"""
    
    def __init__(self):
        self.risk_thresholds = {
            'low': 0.3,
            'medium': 0.6,
            'high': 0.8,
            'critical': 0.95
        }
        self.cache_ttl = 1800  # 30 minutes
        self.min_transactions_for_pattern = 5
        self.suspicious_patterns = {
            'rapid_transactions': 10,  # transactions per hour
            'large_amount_spike': 5.0,  # 5x average amount
            'unusual_time': 0.1,  # 10% of transactions at unusual hours
            'location_mismatch': 0.8,  # 80% location mismatch
            'device_mismatch': 0.7  # 70% device mismatch
        }
        
    async def analyze_order_fraud(
        self, 
        order_id: int, 
        db: AsyncSession
    ) -> FraudRiskScore:
        """Analyze order for potential fraud"""
        try:
            # Get order details
            order = await db.get(Order, order_id)
            if not order:
                return FraudRiskScore(
                    entity_id=order_id,
                    entity_type='order',
                    risk_score=0.0,
                    risk_level='low',
                    risk_factors=[],
                    confidence=0.0,
                    timestamp=datetime.utcnow(),
                    metadata={'error': 'Order not found'}
                )
            
            # Calculate fraud risk score
            risk_score = await self._calculate_order_risk_score(order, db)
            risk_level = self._get_risk_level(risk_score)
            risk_factors = await self._identify_order_risk_factors(order, db)
            
            # Create fraud risk score
            fraud_score = FraudRiskScore(
                entity_id=order_id,
                entity_type='order',
                risk_score=risk_score,
                risk_level=risk_level,
                risk_factors=risk_factors,
                confidence=0.8,  # Base confidence
                timestamp=datetime.utcnow(),
                metadata={
                    'order_amount': float(order.total_amount),
                    'user_id': order.user_id,
                    'delivery_method': order.delivery_method,
                    'order_status': order.status
                }
            )
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'fraud_detection_order',
                PredictionResult(
                    prediction=risk_score,
                    confidence=0.8,
                    model_version='1.0.0',
                    features_used=risk_factors,
                    timestamp=datetime.utcnow()
                )
            )
            
            # Create alert if risk is high
            if risk_level in ['high', 'critical']:
                await self._create_fraud_alert(fraud_score)
            
            return fraud_score
            
        except Exception as e:
            logger.error(f"Error analyzing order fraud for {order_id}: {e}")
            return FraudRiskScore(
                entity_id=order_id,
                entity_type='order',
                risk_score=0.5,  # Medium risk on error
                risk_level='medium',
                risk_factors=['analysis_error'],
                confidence=0.0,
                timestamp=datetime.utcnow(),
                metadata={'error': str(e)}
            )
    
    async def analyze_payment_fraud(
        self, 
        payment_id: int, 
        db: AsyncSession
    ) -> FraudRiskScore:
        """Analyze payment for potential fraud"""
        try:
            # Get payment details
            payment = await db.get(Payment, payment_id)
            if not payment:
                return FraudRiskScore(
                    entity_id=payment_id,
                    entity_type='payment',
                    risk_score=0.0,
                    risk_level='low',
                    risk_factors=[],
                    confidence=0.0,
                    timestamp=datetime.utcnow(),
                    metadata={'error': 'Payment not found'}
                )
            
            # Calculate fraud risk score
            risk_score = await self._calculate_payment_risk_score(payment, db)
            risk_level = self._get_risk_level(risk_score)
            risk_factors = await self._identify_payment_risk_factors(payment, db)
            
            # Create fraud risk score
            fraud_score = FraudRiskScore(
                entity_id=payment_id,
                entity_type='payment',
                risk_score=risk_score,
                risk_level=risk_level,
                risk_factors=risk_factors,
                confidence=0.8,
                timestamp=datetime.utcnow(),
                metadata={
                    'payment_amount': float(payment.amount),
                    'provider': payment.provider,
                    'user_id': payment.user_id,
                    'payment_status': payment.status
                }
            )
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'fraud_detection_payment',
                PredictionResult(
                    prediction=risk_score,
                    confidence=0.8,
                    model_version='1.0.0',
                    features_used=risk_factors,
                    timestamp=datetime.utcnow()
                )
            )
            
            # Create alert if risk is high
            if risk_level in ['high', 'critical']:
                await self._create_fraud_alert(fraud_score)
            
            return fraud_score
            
        except Exception as e:
            logger.error(f"Error analyzing payment fraud for {payment_id}: {e}")
            return FraudRiskScore(
                entity_id=payment_id,
                entity_type='payment',
                risk_score=0.5,
                risk_level='medium',
                risk_factors=['analysis_error'],
                confidence=0.0,
                timestamp=datetime.utcnow(),
                metadata={'error': str(e)}
            )
    
    async def analyze_user_fraud(
        self, 
        user_id: int, 
        db: AsyncSession
    ) -> FraudRiskScore:
        """Analyze user for potential fraud patterns"""
        try:
            # Get user transaction patterns
            transaction_pattern = await self._analyze_user_transaction_pattern(user_id, db)
            
            # Calculate fraud risk score
            risk_score = await self._calculate_user_risk_score(transaction_pattern, db)
            risk_level = self._get_risk_level(risk_score)
            risk_factors = await self._identify_user_risk_factors(transaction_pattern, db)
            
            # Create fraud risk score
            fraud_score = FraudRiskScore(
                entity_id=user_id,
                entity_type='user',
                risk_score=risk_score,
                risk_level=risk_level,
                risk_factors=risk_factors,
                confidence=0.7,
                timestamp=datetime.utcnow(),
                metadata={
                    'pattern_type': transaction_pattern.pattern_type,
                    'transaction_frequency': transaction_pattern.frequency,
                    'amount_range': transaction_pattern.amount_range
                }
            )
            
            # Record prediction for performance tracking
            await model_performance_tracker.record_prediction(
                'fraud_detection_user',
                PredictionResult(
                    prediction=risk_score,
                    confidence=0.7,
                    model_version='1.0.0',
                    features_used=risk_factors,
                    timestamp=datetime.utcnow()
                )
            )
            
            # Create alert if risk is high
            if risk_level in ['high', 'critical']:
                await self._create_fraud_alert(fraud_score)
            
            return fraud_score
            
        except Exception as e:
            logger.error(f"Error analyzing user fraud for {user_id}: {e}")
            return FraudRiskScore(
                entity_id=user_id,
                entity_type='user',
                risk_score=0.5,
                risk_level='medium',
                risk_factors=['analysis_error'],
                confidence=0.0,
                timestamp=datetime.utcnow(),
                metadata={'error': str(e)}
            )
    
    async def _calculate_order_risk_score(self, order: Order, db: AsyncSession) -> float:
        """Calculate fraud risk score for an order"""
        try:
            risk_score = 0.0
            risk_factors = []
            
            # 1. Order amount analysis
            amount_risk = await self._analyze_order_amount_risk(order, db)
            risk_score += amount_risk * 0.3
            if amount_risk > 0.5:
                risk_factors.append('unusual_order_amount')
            
            # 2. User behavior analysis
            user_behavior_risk = await self._analyze_user_behavior_risk(order.user_id, db)
            risk_score += user_behavior_risk * 0.25
            if user_behavior_risk > 0.5:
                risk_factors.append('suspicious_user_behavior')
            
            # 3. Delivery method analysis
            delivery_risk = await self._analyze_delivery_method_risk(order, db)
            risk_score += delivery_risk * 0.2
            if delivery_risk > 0.5:
                risk_factors.append('suspicious_delivery_method')
            
            # 4. Time pattern analysis
            time_risk = await self._analyze_order_time_risk(order, db)
            risk_score += time_risk * 0.15
            if time_risk > 0.5:
                risk_factors.append('unusual_order_time')
            
            # 5. Product analysis
            product_risk = await self._analyze_order_products_risk(order, db)
            risk_score += product_risk * 0.1
            if product_risk > 0.5:
                risk_factors.append('suspicious_product_combination')
            
            return min(1.0, risk_score)
            
        except Exception as e:
            logger.error(f"Error calculating order risk score: {e}")
            return 0.5
    
    async def _calculate_payment_risk_score(self, payment: Payment, db: AsyncSession) -> float:
        """Calculate fraud risk score for a payment"""
        try:
            risk_score = 0.0
            risk_factors = []
            
            # 1. Payment amount analysis
            amount_risk = await self._analyze_payment_amount_risk(payment, db)
            risk_score += amount_risk * 0.3
            if amount_risk > 0.5:
                risk_factors.append('unusual_payment_amount')
            
            # 2. Payment provider analysis
            provider_risk = await self._analyze_payment_provider_risk(payment, db)
            risk_score += provider_risk * 0.25
            if provider_risk > 0.5:
                risk_factors.append('suspicious_payment_provider')
            
            # 3. User payment history analysis
            history_risk = await self._analyze_user_payment_history_risk(payment.user_id, db)
            risk_score += history_risk * 0.25
            if history_risk > 0.5:
                risk_factors.append('suspicious_payment_history')
            
            # 4. Time pattern analysis
            time_risk = await self._analyze_payment_time_risk(payment, db)
            risk_score += time_risk * 0.2
            if time_risk > 0.5:
                risk_factors.append('unusual_payment_time')
            
            return min(1.0, risk_score)
            
        except Exception as e:
            logger.error(f"Error calculating payment risk score: {e}")
            return 0.5
    
    async def _calculate_user_risk_score(self, pattern: TransactionPattern, db: AsyncSession) -> float:
        """Calculate fraud risk score for a user based on transaction patterns"""
        try:
            risk_score = 0.0
            risk_factors = []
            
            # 1. Transaction frequency analysis
            frequency_risk = self._analyze_transaction_frequency_risk(pattern.frequency)
            risk_score += frequency_risk * 0.3
            if frequency_risk > 0.5:
                risk_factors.append('unusual_transaction_frequency')
            
            # 2. Amount pattern analysis
            amount_risk = self._analyze_amount_pattern_risk(pattern.amount_range)
            risk_score += amount_risk * 0.25
            if amount_risk > 0.5:
                risk_factors.append('suspicious_amount_pattern')
            
            # 3. Time pattern analysis
            time_risk = self._analyze_time_pattern_risk(pattern.time_pattern)
            risk_score += time_risk * 0.25
            if time_risk > 0.5:
                risk_factors.append('unusual_time_pattern')
            
            # 4. Location pattern analysis
            location_risk = self._analyze_location_pattern_risk(pattern.location_pattern)
            risk_score += location_risk * 0.2
            if location_risk > 0.5:
                risk_factors.append('suspicious_location_pattern')
            
            return min(1.0, risk_score)
            
        except Exception as e:
            logger.error(f"Error calculating user risk score: {e}")
            return 0.5
    
    # Risk analysis helper methods
    async def _analyze_order_amount_risk(self, order: Order, db: AsyncSession) -> float:
        """Analyze order amount for fraud risk"""
        try:
            # Get user's average order amount
            result = await db.execute(
                select(func.avg(Order.total_amount))
                .where(Order.user_id == order.user_id)
                .where(Order.status.in_(["completed", "delivered"]))
            )
            avg_amount = result.scalar() or 0.0
            
            if avg_amount == 0:
                return 0.3  # New user, moderate risk
            
            # Calculate risk based on deviation from average
            deviation = abs(float(order.total_amount) - avg_amount) / avg_amount
            
            if deviation > 3.0:  # 3x average
                return 0.9
            elif deviation > 2.0:  # 2x average
                return 0.7
            elif deviation > 1.5:  # 1.5x average
                return 0.5
            else:
                return 0.2
                
        except Exception as e:
            logger.error(f"Error analyzing order amount risk: {e}")
            return 0.5
    
    async def _analyze_user_behavior_risk(self, user_id: int, db: AsyncSession) -> float:
        """Analyze user behavior for fraud risk"""
        try:
            # Get user's recent activity
            recent_orders = await db.execute(
                select(Order)
                .where(Order.user_id == user_id)
                .where(Order.created_at >= datetime.utcnow() - timedelta(hours=24))
                .order_by(Order.created_at.desc())
            )
            recent_orders = recent_orders.scalars().all()
            
            if len(recent_orders) > self.suspicious_patterns['rapid_transactions']:
                return 0.8  # High risk for rapid transactions
            
            # Check for unusual patterns
            if len(recent_orders) > 5:
                return 0.6  # Moderate risk for high activity
            
            return 0.2  # Low risk for normal activity
            
        except Exception as e:
            logger.error(f"Error analyzing user behavior risk: {e}")
            return 0.5
    
    async def _analyze_delivery_method_risk(self, order: Order, db: AsyncSession) -> float:
        """Analyze delivery method for fraud risk"""
        try:
            # High risk for local pickup with large amounts
            if (order.delivery_method == "local_pickup" and 
                float(order.total_amount) > 10000):  # KES 10,000
                return 0.7
            
            # Moderate risk for self-delivery with large amounts
            if (order.delivery_method == "self_delivery" and 
                float(order.total_amount) > 15000):  # KES 15,000
                return 0.5
            
            return 0.2  # Low risk for normal delivery methods
            
        except Exception as e:
            logger.error(f"Error analyzing delivery method risk: {e}")
            return 0.5
    
    async def _analyze_order_time_risk(self, order: Order, db: AsyncSession) -> float:
        """Analyze order time for fraud risk"""
        try:
            order_hour = order.created_at.hour
            
            # High risk for orders at unusual hours (2 AM - 6 AM)
            if 2 <= order_hour <= 6:
                return 0.8
            
            # Moderate risk for late night orders (11 PM - 2 AM)
            if 23 <= order_hour or order_hour <= 2:
                return 0.6
            
            return 0.2  # Low risk for normal business hours
            
        except Exception as e:
            logger.error(f"Error analyzing order time risk: {e}")
            return 0.5
    
    async def _analyze_order_products_risk(self, order: Order, db: AsyncSession) -> float:
        """Analyze order products for fraud risk"""
        try:
            # Get order items
            result = await db.execute(
                select(OrderItem)
                .where(OrderItem.order_id == order.id)
            )
            order_items = result.scalars().all()
            
            if not order_items:
                return 0.3  # Moderate risk for empty orders
            
            # Check for high-value electronics or luxury items
            high_risk_categories = ['electronics', 'luxury', 'jewelry']
            high_risk_count = 0
            
            for item in order_items:
                # In production, you'd check product categories
                if float(item.unit_price) > 50000:  # KES 50,000
                    high_risk_count += 1
            
            if high_risk_count > 0:
                return 0.6  # Moderate risk for high-value items
            
            return 0.2  # Low risk for normal products
            
        except Exception as e:
            logger.error(f"Error analyzing order products risk: {e}")
            return 0.5
    
    # Payment risk analysis methods
    async def _analyze_payment_amount_risk(self, payment: Payment, db: AsyncSession) -> float:
        """Analyze payment amount for fraud risk"""
        try:
            # Get user's average payment amount
            result = await db.execute(
                select(func.avg(Payment.amount))
                .where(Payment.user_id == payment.user_id)
                .where(Payment.status == "completed")
            )
            avg_amount = result.scalar() or 0.0
            
            if avg_amount == 0:
                return 0.3  # New user, moderate risk
            
            # Calculate risk based on deviation from average
            deviation = abs(float(payment.amount) - avg_amount) / avg_amount
            
            if deviation > 5.0:  # 5x average
                return 0.9
            elif deviation > 3.0:  # 3x average
                return 0.7
            elif deviation > 2.0:  # 2x average
                return 0.5
            else:
                return 0.2
                
        except Exception as e:
            logger.error(f"Error analyzing payment amount risk: {e}")
            return 0.5
    
    async def _analyze_payment_provider_risk(self, payment: Payment, db: AsyncSession) -> float:
        """Analyze payment provider for fraud risk"""
        try:
            # M-Pesa specific risk analysis
            if payment.provider == "mpesa":
                # Check for unusual M-Pesa patterns
                if float(payment.amount) > 70000:  # M-Pesa limit is KES 70,000
                    return 0.8  # High risk for exceeding limit
                
                # Check for rapid M-Pesa transactions
                recent_mpesa_payments = await db.execute(
                    select(Payment)
                    .where(Payment.user_id == payment.user_id)
                    .where(Payment.provider == "mpesa")
                    .where(Payment.created_at >= datetime.utcnow() - timedelta(hours=1))
                )
                recent_count = len(recent_mpesa_payments.scalars().all())
                
                if recent_count > 5:
                    return 0.7  # High risk for rapid transactions
            
            return 0.2  # Low risk for normal payment providers
            
        except Exception as e:
            logger.error(f"Error analyzing payment provider risk: {e}")
            return 0.5
    
    async def _analyze_user_payment_history_risk(self, user_id: int, db: AsyncSession) -> float:
        """Analyze user payment history for fraud risk"""
        try:
            # Get user's payment history
            result = await db.execute(
                select(Payment)
                .where(Payment.user_id == user_id)
                .where(Payment.status == "completed")
                .order_by(Payment.created_at.desc())
                .limit(10)
            )
            payment_history = result.scalars().all()
            
            if len(payment_history) < 3:
                return 0.3  # Moderate risk for new users
            
            # Check for failed payment attempts
            failed_payments = await db.execute(
                select(func.count(Payment.id))
                .where(Payment.user_id == user_id)
                .where(Payment.status == "failed")
                .where(Payment.created_at >= datetime.utcnow() - timedelta(hours=24))
            )
            failed_count = failed_payments.scalar() or 0
            
            if failed_count > 3:
                return 0.7  # High risk for multiple failed payments
            
            return 0.2  # Low risk for normal payment history
            
        except Exception as e:
            logger.error(f"Error analyzing user payment history risk: {e}")
            return 0.5
    
    async def _analyze_payment_time_risk(self, payment: Payment, db: AsyncSession) -> float:
        """Analyze payment time for fraud risk"""
        try:
            payment_hour = payment.created_at.hour
            
            # High risk for payments at unusual hours (1 AM - 5 AM)
            if 1 <= payment_hour <= 5:
                return 0.8
            
            # Moderate risk for late night payments (11 PM - 1 AM)
            if 23 <= payment_hour or payment_hour <= 1:
                return 0.6
            
            return 0.2  # Low risk for normal business hours
            
        except Exception as e:
            logger.error(f"Error analyzing payment time risk: {e}")
            return 0.5
    
    # User pattern analysis methods
    async def _analyze_user_transaction_pattern(self, user_id: int, db: AsyncSession) -> TransactionPattern:
        """Analyze user's transaction pattern"""
        try:
            # Get user's recent transactions
            result = await db.execute(
                select(Order)
                .where(Order.user_id == user_id)
                .where(Order.status.in_(["completed", "delivered"]))
                .where(Order.created_at >= datetime.utcnow() - timedelta(days=30))
            )
            recent_orders = result.scalars().all()
            
            if len(recent_orders) < self.min_transactions_for_pattern:
                return TransactionPattern(
                    user_id=user_id,
                    pattern_type='insufficient_data',
                    frequency=0.0,
                    amount_range=(0.0, 0.0),
                    time_pattern={},
                    location_pattern={},
                    device_pattern={}
                )
            
            # Calculate transaction frequency
            days_since_first = (datetime.utcnow() - min(o.created_at for o in recent_orders)).days
            frequency = len(recent_orders) / max(1, days_since_first)
            
            # Calculate amount range
            amounts = [float(o.total_amount) for o in recent_orders]
            amount_range = (min(amounts), max(amounts))
            
            # Calculate time pattern
            time_pattern = defaultdict(int)
            for order in recent_orders:
                hour = order.created_at.hour
                time_pattern[str(hour)] += 1
            
            # Normalize time pattern
            total_orders = len(recent_orders)
            time_pattern = {hour: count / total_orders for hour, count in time_pattern.items()}
            
            # Determine pattern type
            if frequency > 2.0:  # More than 2 transactions per day
                pattern_type = 'suspicious'
            elif frequency > 1.0:  # More than 1 transaction per day
                pattern_type = 'high_activity'
            else:
                pattern_type = 'normal'
            
            return TransactionPattern(
                user_id=user_id,
                pattern_type=pattern_type,
                frequency=frequency,
                amount_range=amount_range,
                time_pattern=time_pattern,
                location_pattern={},  # Placeholder for location analysis
                device_pattern={}     # Placeholder for device analysis
            )
            
        except Exception as e:
            logger.error(f"Error analyzing user transaction pattern: {e}")
            return TransactionPattern(
                user_id=user_id,
                pattern_type='error',
                frequency=0.0,
                amount_range=(0.0, 0.0),
                time_pattern={},
                location_pattern={},
                device_pattern={}
            )
    
    # Pattern risk analysis methods
    def _analyze_transaction_frequency_risk(self, frequency: float) -> float:
        """Analyze transaction frequency for fraud risk"""
        if frequency > 3.0:  # More than 3 transactions per day
            return 0.9
        elif frequency > 2.0:  # More than 2 transactions per day
            return 0.7
        elif frequency > 1.0:  # More than 1 transaction per day
            return 0.5
        else:
            return 0.2
    
    def _analyze_amount_pattern_risk(self, amount_range: Tuple[float, float]) -> float:
        """Analyze amount pattern for fraud risk"""
        min_amount, max_amount = amount_range
        range_size = max_amount - min_amount
        
        if range_size > 100000:  # KES 100,000 range
            return 0.8
        elif range_size > 50000:  # KES 50,000 range
            return 0.6
        elif range_size > 20000:  # KES 20,000 range
            return 0.4
        else:
            return 0.2
    
    def _analyze_time_pattern_risk(self, time_pattern: Dict[str, float]) -> float:
        """Analyze time pattern for fraud risk"""
        # Check for unusual hour patterns
        unusual_hours = ['0', '1', '2', '3', '4', '5', '6']
        unusual_frequency = sum(time_pattern.get(hour, 0) for hour in unusual_hours)
        
        if unusual_frequency > self.suspicious_patterns['unusual_time']:
            return 0.7
        else:
            return 0.2
    
    def _analyze_location_pattern_risk(self, location_pattern: Dict[str, float]) -> float:
        """Analyze location pattern for fraud risk"""
        # Placeholder for location analysis
        # In production, this would analyze geographic patterns
        return 0.2
    
    # Utility methods
    def _get_risk_level(self, risk_score: float) -> str:
        """Get risk level based on risk score"""
        if risk_score >= self.risk_thresholds['critical']:
            return 'critical'
        elif risk_score >= self.risk_thresholds['high']:
            return 'high'
        elif risk_score >= self.risk_thresholds['medium']:
            return 'medium'
        else:
            return 'low'
    
    async def _identify_order_risk_factors(self, order: Order, db: AsyncSession) -> List[str]:
        """Identify specific risk factors for an order"""
        risk_factors = []
        
        # Add risk factors based on analysis
        if float(order.total_amount) > 50000:
            risk_factors.append('high_value_order')
        
        if order.delivery_method == "local_pickup":
            risk_factors.append('local_pickup')
        
        # Add more risk factors as needed
        return risk_factors
    
    async def _identify_payment_risk_factors(self, payment: Payment, db: AsyncSession) -> List[str]:
        """Identify specific risk factors for a payment"""
        risk_factors = []
        
        # Add risk factors based on analysis
        if float(payment.amount) > 70000:
            risk_factors.append('high_value_payment')
        
        if payment.provider == "mpesa":
            risk_factors.append('mpesa_payment')
        
        # Add more risk factors as needed
        return risk_factors
    
    async def _identify_user_risk_factors(self, pattern: TransactionPattern, db: AsyncSession) -> List[str]:
        """Identify specific risk factors for a user"""
        risk_factors = []
        
        # Add risk factors based on pattern analysis
        if pattern.pattern_type == 'suspicious':
            risk_factors.append('suspicious_activity_pattern')
        
        if pattern.frequency > 2.0:
            risk_factors.append('high_transaction_frequency')
        
        # Add more risk factors as needed
        return risk_factors
    
    async def _create_fraud_alert(self, fraud_score: FraudRiskScore):
        """Create a fraud alert for high-risk activity"""
        try:
            alert = FraudAlert(
                alert_id=f"fraud_{fraud_score.entity_type}_{fraud_score.entity_id}_{int(time.time())}",
                entity_id=fraud_score.entity_id,
                entity_type=fraud_score.entity_type,
                alert_type='fraud_detection',
                severity=fraud_score.risk_level,
                description=f"High fraud risk detected for {fraud_score.entity_type} {fraud_score.entity_id}",
                risk_score=fraud_score.risk_score,
                created_at=datetime.utcnow(),
                status='new',
                assigned_to=None,
                notes=[f"Risk factors: {', '.join(fraud_score.risk_factors)}"]
            )
            
            # In production, this would store the alert in a database
            logger.warning(f"Fraud alert created: {alert.alert_id} - {alert.description}")
            
        except Exception as e:
            logger.error(f"Error creating fraud alert: {e}")

# Global instance
fraud_detection_engine = FraudDetectionEngine()
