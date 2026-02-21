"""
Tests for Fraud Detection System
Tests all fraud detection algorithms, risk scoring, and alert generation
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from app.core.fraud_detection import (
    FraudDetectionEngine,
    FraudRiskScore,
    FraudAlert,
    TransactionPattern
)
from app.core.ml_infrastructure import FeatureVector, PredictionResult


class TestFraudDetectionEngine:
    """Test suite for Fraud Detection Engine"""
    
    @pytest.fixture
    def engine(self):
        """Create a fresh fraud detection engine instance"""
        return FraudDetectionEngine()
    
    @pytest.fixture
    def mock_order(self):
        """Mock order for testing"""
        order = MagicMock()
        order.id = 1
        order.user_id = 1
        order.total_amount = 5000.0
        order.delivery_method = "home_delivery"
        order.status = "pending"
        order.created_at = datetime.utcnow()
        return order
    
    @pytest.fixture
    def mock_payment(self):
        """Mock payment for testing"""
        payment = MagicMock()
        payment.id = 1
        payment.user_id = 1
        payment.amount = 5000.0
        payment.provider = "mpesa"
        payment.status = "completed"
        payment.created_at = datetime.utcnow()
        return payment
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session for testing"""
        return AsyncMock()
    
    @pytest.mark.asyncio
    async def test_analyze_order_fraud_success(self, engine, mock_order, mock_db_session):
        """Test successful order fraud analysis"""
        with patch.object(engine, '_calculate_order_risk_score') as mock_calc, \
             patch.object(engine, '_identify_order_risk_factors') as mock_factors, \
             patch.object(engine, '_create_fraud_alert') as mock_alert:
            
            mock_calc.return_value = 0.7
            mock_factors.return_value = ['high_value_order', 'unusual_delivery_method']
            
            result = await engine.analyze_order_fraud(order_id=1, db=mock_db_session)
            
            assert isinstance(result, FraudRiskScore)
            assert result.entity_id == 1
            assert result.entity_type == 'order'
            assert result.risk_score == 0.7
            assert result.risk_level == 'medium'
            assert 'high_value_order' in result.risk_factors
    
    @pytest.mark.asyncio
    async def test_analyze_order_fraud_not_found(self, engine, mock_db_session):
        """Test order fraud analysis when order not found"""
        mock_db_session.get.return_value = None
        
        result = await engine.analyze_order_fraud(order_id=999, db=mock_db_session)
        
        assert isinstance(result, FraudRiskScore)
        assert result.risk_score == 0.0
        assert result.risk_level == 'low'
        assert 'error' in result.metadata
    
    @pytest.mark.asyncio
    async def test_analyze_payment_fraud_success(self, engine, mock_payment, mock_db_session):
        """Test successful payment fraud analysis"""
        with patch.object(engine, '_calculate_payment_risk_score') as mock_calc, \
             patch.object(engine, '_identify_payment_risk_factors') as mock_factors, \
             patch.object(engine, '_create_fraud_alert') as mock_alert:
            
            mock_calc.return_value = 0.6
            mock_factors.return_value = ['high_value_payment', 'mpesa_payment']
            
            result = await engine.analyze_payment_fraud(payment_id=1, db=mock_db_session)
            
            assert isinstance(result, FraudRiskScore)
            assert result.entity_id == 1
            assert result.entity_type == 'payment'
            assert result.risk_score == 0.6
            assert result.risk_level == 'medium'
            assert 'high_value_payment' in result.risk_factors
    
    @pytest.mark.asyncio
    async def test_analyze_payment_fraud_not_found(self, engine, mock_db_session):
        """Test payment fraud analysis when payment not found"""
        mock_db_session.get.return_value = None
        
        result = await engine.analyze_payment_fraud(payment_id=999, db=mock_db_session)
        
        assert isinstance(result, FraudRiskScore)
        assert result.risk_score == 0.0
        assert result.risk_level == 'low'
        assert 'error' in result.metadata
    
    @pytest.mark.asyncio
    async def test_analyze_user_fraud_success(self, engine, mock_db_session):
        """Test successful user fraud analysis"""
        with patch.object(engine, '_analyze_user_transaction_pattern') as mock_pattern, \
             patch.object(engine, '_calculate_user_risk_score') as mock_calc, \
             patch.object(engine, '_identify_user_risk_factors') as mock_factors, \
             patch.object(engine, '_create_fraud_alert') as mock_alert:
            
            mock_pattern.return_value = TransactionPattern(
                user_id=1, pattern_type='normal', frequency=1.0,
                amount_range=(1000.0, 5000.0), time_pattern={},
                location_pattern={}, device_pattern={}
            )
            mock_calc.return_value = 0.4
            mock_factors.return_value = ['moderate_activity']
            
            result = await engine.analyze_user_fraud(user_id=1, db=mock_db_session)
            
            assert isinstance(result, FraudRiskScore)
            assert result.entity_id == 1
            assert result.entity_type == 'user'
            assert result.risk_score == 0.4
            assert result.risk_level == 'low'
            assert 'moderate_activity' in result.risk_factors
    
    @pytest.mark.asyncio
    async def test_calculate_order_risk_score(self, engine, mock_order, mock_db_session):
        """Test order risk score calculation"""
        with patch.object(engine, '_analyze_order_amount_risk') as mock_amount, \
             patch.object(engine, '_analyze_user_behavior_risk') as mock_behavior, \
             patch.object(engine, '_analyze_delivery_method_risk') as mock_delivery, \
             patch.object(engine, '_analyze_order_time_risk') as mock_time, \
             patch.object(engine, '_analyze_order_products_risk') as mock_products:
            
            mock_amount.return_value = 0.3
            mock_behavior.return_value = 0.2
            mock_delivery.return_value = 0.2
            mock_time.return_value = 0.2
            mock_products.return_value = 0.1
            
            risk_score = await engine._calculate_order_risk_score(mock_order, mock_db_session)
            
            assert isinstance(risk_score, float)
            assert 0.0 <= risk_score <= 1.0
            # Expected: 0.3*0.3 + 0.2*0.25 + 0.2*0.2 + 0.2*0.15 + 0.1*0.1 = 0.09 + 0.05 + 0.04 + 0.03 + 0.01 = 0.22
            assert abs(risk_score - 0.22) < 0.01
    
    @pytest.mark.asyncio
    async def test_calculate_payment_risk_score(self, engine, mock_payment, mock_db_session):
        """Test payment risk score calculation"""
        with patch.object(engine, '_analyze_payment_amount_risk') as mock_amount, \
             patch.object(engine, '_analyze_payment_provider_risk') as mock_provider, \
             patch.object(engine, '_analyze_user_payment_history_risk') as mock_history, \
             patch.object(engine, '_analyze_payment_time_risk') as mock_time:
            
            mock_amount.return_value = 0.3
            mock_provider.return_value = 0.2
            mock_history.return_value = 0.2
            mock_time.return_value = 0.2
            
            risk_score = await engine._calculate_payment_risk_score(mock_payment, mock_db_session)
            
            assert isinstance(risk_score, float)
            assert 0.0 <= risk_score <= 1.0
            # Expected: 0.3*0.3 + 0.2*0.25 + 0.2*0.25 + 0.2*0.2 = 0.09 + 0.05 + 0.05 + 0.04 = 0.23
            assert abs(risk_score - 0.23) < 0.01
    
    @pytest.mark.asyncio
    async def test_analyze_order_amount_risk(self, engine, mock_order, mock_db_session):
        """Test order amount risk analysis"""
        # Mock user's average order amount
        mock_result = MagicMock()
        mock_result.scalar.return_value = 3000.0
        mock_db_session.execute.return_value = mock_result
        
        risk_score = await engine._analyze_order_amount_risk(mock_order, mock_db_session)
        
        assert isinstance(risk_score, float)
        assert 0.0 <= risk_score <= 1.0
        # Order amount (5000) vs average (3000) = 1.67x, should be moderate risk
        assert risk_score > 0.1
    
    @pytest.mark.asyncio
    async def test_analyze_user_behavior_risk(self, engine, mock_db_session):
        """Test user behavior risk analysis"""
        # Mock recent orders
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [MagicMock() for _ in range(3)]
        mock_db_session.execute.return_value = mock_result
        
        risk_score = await engine._analyze_user_behavior_risk(user_id=1, db=mock_db_session)
        
        assert isinstance(risk_score, float)
        assert 0.0 <= risk_score <= 1.0
        # 3 orders in 24 hours should be moderate risk
        assert risk_score >= 0.2
    
    @pytest.mark.asyncio
    async def test_analyze_delivery_method_risk(self, engine, mock_order):
        """Test delivery method risk analysis"""
        # Test local pickup with high amount
        mock_order.delivery_method = "local_pickup"
        mock_order.total_amount = 15000.0
        
        risk_score = await engine._analyze_delivery_method_risk(mock_order, None)
        
        assert isinstance(risk_score, float)
        assert 0.0 <= risk_score <= 1.0
        # Local pickup with high amount should be high risk
        assert risk_score > 0.5
    
    @pytest.mark.asyncio
    async def test_analyze_order_time_risk(self, engine, mock_order):
        """Test order time risk analysis"""
        # Test unusual hour (3 AM)
        mock_order.created_at = datetime.utcnow().replace(hour=3)
        
        risk_score = await engine._analyze_order_time_risk(mock_order, None)
        
        assert isinstance(risk_score, float)
        assert 0.0 <= risk_score <= 1.0
        # 3 AM should be high risk
        assert risk_score > 0.7
    
    @pytest.mark.asyncio
    async def test_analyze_payment_provider_risk_mpesa(self, engine, mock_payment, mock_db_session):
        """Test M-Pesa payment provider risk analysis"""
        # Mock recent M-Pesa payments
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [MagicMock() for _ in range(6)]
        mock_db_session.execute.return_value = mock_result
        
        risk_score = await engine._analyze_payment_provider_risk(mock_payment, mock_db_session)
        
        assert isinstance(risk_score, float)
        assert 0.0 <= risk_score <= 1.0
        # 6 M-Pesa payments in 1 hour should be high risk
        assert risk_score >= 0.5
    
    @pytest.mark.asyncio
    async def test_analyze_user_transaction_pattern(self, engine, mock_db_session):
        """Test user transaction pattern analysis"""
        # Mock recent orders
        mock_orders = []
        for i in range(10):
            order = MagicMock()
            order.created_at = datetime.utcnow() - timedelta(days=i)
            mock_orders.append(order)
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_orders
        mock_db_session.execute.return_value = mock_result
        
        pattern = await engine._analyze_user_transaction_pattern(user_id=1, db=mock_db_session)
        
        assert isinstance(pattern, TransactionPattern)
        assert pattern.user_id == 1
        assert pattern.pattern_type in ['normal', 'high_activity', 'suspicious']
        assert pattern.frequency > 0
    
    def test_get_risk_level(self, engine):
        """Test risk level determination"""
        assert engine._get_risk_level(0.1) == 'low'
        assert engine._get_risk_level(0.5) == 'low'
        assert engine._get_risk_level(0.8) == 'high'
        assert engine._get_risk_level(0.96) == 'critical'
    
    @pytest.mark.asyncio
    async def test_create_fraud_alert(self, engine):
        """Test fraud alert creation"""
        fraud_score = FraudRiskScore(
            entity_id=1, entity_type='order', risk_score=0.8,
            risk_level='high', risk_factors=['high_value'], confidence=0.8,
            timestamp=datetime.utcnow(), metadata={}
        )
        
        with patch('app.core.fraud_detection.logger') as mock_logger:
            await engine._create_fraud_alert(fraud_score)
            
            # Should log a warning
            mock_logger.warning.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_identify_order_risk_factors(self, engine, mock_order, mock_db_session):
        """Test order risk factor identification"""
        risk_factors = await engine._identify_order_risk_factors(mock_order, mock_db_session)
        
        assert isinstance(risk_factors, list)
        # High value order (>50000) should not be flagged for 5000 order
        assert 'high_value_order' not in risk_factors
    
    @pytest.mark.asyncio
    async def test_identify_payment_risk_factors(self, engine, mock_payment, mock_db_session):
        """Test payment risk factor identification"""
        risk_factors = await engine._identify_payment_risk_factors(mock_payment, mock_db_session)
        
        assert isinstance(risk_factors, list)
        # M-Pesa payment should be flagged
        assert 'mpesa_payment' in risk_factors
        # High value payment (>70000) should not be flagged for 5000 payment
        assert 'high_value_payment' not in risk_factors


class TestFraudRiskScore:
    """Test suite for FraudRiskScore dataclass"""
    
    def test_fraud_risk_score_creation(self):
        """Test creating FraudRiskScore instance"""
        risk_score = FraudRiskScore(
            entity_id=1,
            entity_type='order',
            risk_score=0.8,
            risk_level='high',
            risk_factors=['high_value', 'unusual_time'],
            confidence=0.8,
            timestamp=datetime.utcnow(),
            metadata={'order_amount': 5000.0}
        )
        
        assert risk_score.entity_id == 1
        assert risk_score.entity_type == 'order'
        assert risk_score.risk_score == 0.8
        assert risk_score.risk_level == 'high'
        assert 'high_value' in risk_score.risk_factors
        assert 'unusual_time' in risk_score.risk_factors
        assert risk_score.confidence == 0.8
        assert risk_score.metadata['order_amount'] == 5000.0


class TestFraudAlert:
    """Test suite for FraudAlert dataclass"""
    
    def test_fraud_alert_creation(self):
        """Test creating FraudAlert instance"""
        alert = FraudAlert(
            alert_id="fraud_order_1_1234567890",
            entity_id=1,
            entity_type='order',
            alert_type='fraud_detection',
            severity='high',
            description="High fraud risk detected for order 1",
            risk_score=0.8,
            created_at=datetime.utcnow(),
            status='new',
            assigned_to=None,
            notes=["Risk factors: high_value, unusual_time"]
        )
        
        assert alert.alert_id == "fraud_order_1_1234567890"
        assert alert.entity_id == 1
        assert alert.entity_type == 'order'
        assert alert.alert_type == 'fraud_detection'
        assert alert.severity == 'high'
        assert alert.risk_score == 0.8
        assert alert.status == 'new'
        assert "high_value" in alert.notes[0]


class TestTransactionPattern:
    """Test suite for TransactionPattern dataclass"""
    
    def test_transaction_pattern_creation(self):
        """Test creating TransactionPattern instance"""
        pattern = TransactionPattern(
            user_id=1,
            pattern_type='normal',
            frequency=1.0,
            amount_range=(1000.0, 5000.0),
            time_pattern={'9': 0.3, '10': 0.4, '11': 0.3},
            location_pattern={'nairobi': 0.8, 'mombasa': 0.2},
            device_pattern={'mobile': 0.7, 'desktop': 0.3}
        )
        
        assert pattern.user_id == 1
        assert pattern.pattern_type == 'normal'
        assert pattern.frequency == 1.0
        assert pattern.amount_range == (1000.0, 5000.0)
        assert pattern.time_pattern['9'] == 0.3
        assert pattern.location_pattern['nairobi'] == 0.8
        assert pattern.device_pattern['mobile'] == 0.7


if __name__ == "__main__":
    pytest.main([__file__])
