"""
A/B Testing Framework for Modish Mix Store Backend
Provides feature flags, experiment management, and statistical analysis
"""
import asyncio
import json
import time
import hashlib
import random
from typing import Dict, List, Optional, Tuple, Any, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.core.config import settings
from app.models.user import User
from app.db.database import get_db

logger = get_logger(__name__)

class ExperimentStatus(Enum):
    """Experiment status enumeration"""
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"

class ExperimentType(Enum):
    """Experiment type enumeration"""
    FEATURE_FLAG = "feature_flag"
    UI_UX = "ui_ux"
    PRICING = "pricing"
    CONTENT = "content"
    ALGORITHM = "algorithm"

class VariantType(Enum):
    """Variant type enumeration"""
    CONTROL = "control"
    TREATMENT = "treatment"
    MULTIVARIATE = "multivariate"

@dataclass
class Experiment:
    """Experiment configuration and metadata"""
    id: str
    name: str
    description: str
    status: ExperimentStatus
    type: ExperimentType
    start_date: datetime
    end_date: Optional[datetime]
    traffic_split: Dict[str, float]  # variant_name -> percentage
    target_audience: Dict[str, Any]  # audience criteria
    goals: List[str]  # conversion goals
    created_at: datetime
    updated_at: datetime
    created_by: int  # user_id

@dataclass
class Variant:
    """Experiment variant configuration"""
    id: str
    experiment_id: str
    name: str
    type: VariantType
    configuration: Dict[str, Any]  # variant-specific settings
    traffic_percentage: float
    is_active: bool
    created_at: datetime

@dataclass
class ExperimentResult:
    """Experiment results and metrics"""
    experiment_id: str
    variant_name: str
    impressions: int
    conversions: int
    conversion_rate: float
    revenue: float
    avg_order_value: float
    statistical_significance: float
    confidence_interval: Tuple[float, float]
    sample_size: int
    last_updated: datetime

@dataclass
class UserAssignment:
    """User assignment to experiment variants"""
    user_id: int
    experiment_id: str
    variant_name: str
    assigned_at: datetime
    last_seen: datetime
    is_active: bool

class ABTestingFramework:
    """Main A/B testing framework for experiments and feature flags"""
    
    def __init__(self):
        self.cache_ttl = 300  # 5 minutes cache
        self.min_sample_size = 100  # Minimum sample size for statistical significance
        self.confidence_level = 0.95  # 95% confidence level
        self.experiment_cache = {}
        self.user_assignments_cache = {}
        
    async def create_experiment(
        self,
        name: str,
        description: str,
        experiment_type: ExperimentType,
        variants: List[Dict[str, Any]],
        traffic_split: Dict[str, float],
        target_audience: Dict[str, Any],
        goals: List[str],
        start_date: datetime,
        end_date: Optional[datetime],
        created_by: int
    ) -> Dict[str, Any]:
        """Create a new A/B test experiment"""
        try:
            # Validate traffic split
            if not self._validate_traffic_split(traffic_split):
                return {"error": "Invalid traffic split - must sum to 100%"}
            
            # Generate experiment ID
            experiment_id = self._generate_experiment_id(name)
            
            # Create experiment
            experiment = Experiment(
                id=experiment_id,
                name=name,
                description=description,
                status=ExperimentStatus.DRAFT,
                type=experiment_type,
                start_date=start_date,
                end_date=end_date,
                traffic_split=traffic_split,
                target_audience=target_audience,
                goals=goals,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                created_by=created_by
            )
            
            # Store experiment (in production, this would go to database)
            await self._store_experiment(experiment)
            
            # Create variants
            for variant_config in variants:
                variant = Variant(
                    id=self._generate_variant_id(experiment_id, variant_config["name"]),
                    experiment_id=experiment_id,
                    name=variant_config["name"],
                    type=VariantType(variant_config.get("type", "treatment")),
                    configuration=variant_config.get("configuration", {}),
                    traffic_percentage=traffic_split.get(variant_config["name"], 0.0),
                    is_active=True,
                    created_at=datetime.utcnow()
                )
                await self._store_variant(variant)
            
            logger.info(f"Created experiment: {experiment_id} - {name}")
            
            return {
                "status": "success",
                "experiment_id": experiment_id,
                "experiment": asdict(experiment),
                "variants": [asdict(v) for v in variants]
            }
            
        except Exception as e:
            logger.error(f"Error creating experiment: {e}")
            return {"error": str(e)}
    
    async def get_user_variant(
        self, 
        user_id: int, 
        experiment_id: str,
        force_variant: Optional[str] = None
    ) -> Optional[str]:
        """Get the variant assigned to a user for an experiment"""
        try:
            # Check if user is already assigned
            assignment = await self._get_user_assignment(user_id, experiment_id)
            if assignment and assignment.is_active:
                return assignment.variant_name
            
            # Check if experiment is active
            experiment = await self._get_experiment(experiment_id)
            if not experiment or experiment.status != ExperimentStatus.ACTIVE:
                return None
            
            # Check if user meets target audience criteria
            if not await self._user_matches_audience(user_id, experiment.target_audience):
                return None
            
            # Force variant if specified (for admin/testing)
            if force_variant:
                variant_name = force_variant
            else:
                # Assign variant based on traffic split
                variant_name = self._assign_variant(experiment.traffic_split, user_id)
            
            # Create user assignment
            assignment = UserAssignment(
                user_id=user_id,
                experiment_id=experiment_id,
                variant_name=variant_name,
                assigned_at=datetime.utcnow(),
                last_seen=datetime.utcnow(),
                is_active=True
            )
            
            await self._store_user_assignment(assignment)
            
            return variant_name
            
        except Exception as e:
            logger.error(f"Error getting user variant for {user_id} in {experiment_id}: {e}")
            return None
    
    async def get_feature_flag(
        self, 
        user_id: int, 
        feature_name: str,
        default_value: Any = False
    ) -> Any:
        """Get a feature flag value for a user"""
        try:
            # Look for active feature flag experiments
            feature_experiments = await self._get_feature_flag_experiments(feature_name)
            
            for experiment in feature_experiments:
                if experiment.status == ExperimentStatus.ACTIVE:
                    variant_name = await self.get_user_variant(user_id, experiment.id)
                    if variant_name:
                        variant = await self._get_variant(experiment.id, variant_name)
                        if variant:
                            return variant.configuration.get("enabled", default_value)
            
            return default_value
            
        except Exception as e:
            logger.error(f"Error getting feature flag {feature_name} for user {user_id}: {e}")
            return default_value
    
    # Helper methods
    def _validate_traffic_split(self, traffic_split: Dict[str, float]) -> bool:
        """Validate that traffic split percentages sum to 100%"""
        total = sum(traffic_split.values())
        return abs(total - 100.0) < 0.01  # Allow small floating point errors
    
    def _generate_experiment_id(self, name: str) -> str:
        """Generate a unique experiment ID"""
        timestamp = str(int(time.time()))
        name_hash = hashlib.md5(name.encode()).hexdigest()[:8]
        return f"exp_{timestamp}_{name_hash}"
    
    def _generate_variant_id(self, experiment_id: str, variant_name: str) -> str:
        """Generate a unique variant ID"""
        name_hash = hashlib.md5(f"{experiment_id}_{variant_name}".encode()).hexdigest()[:8]
        return f"var_{name_hash}"
    
    def _assign_variant(self, traffic_split: Dict[str, float], user_id: int) -> str:
        """Assign a variant to a user based on traffic split"""
        # Use user ID to ensure consistent assignment
        random.seed(user_id)
        
        # Generate random number and assign based on traffic split
        rand_val = random.random() * 100
        
        cumulative = 0
        for variant_name, percentage in traffic_split.items():
            cumulative += percentage
            if rand_val <= cumulative:
                return variant_name
        
        # Fallback to first variant
        return list(traffic_split.keys())[0]
    
    # Database helper methods (placeholder implementations)
    async def _store_experiment(self, experiment: Experiment):
        """Store experiment in database (placeholder)"""
        self.experiment_cache[experiment.id] = experiment
    
    async def _store_variant(self, variant: Variant):
        """Store variant in database (placeholder)"""
        pass
    
    async def _store_user_assignment(self, assignment: UserAssignment):
        """Store user assignment in database (placeholder)"""
        self.user_assignments_cache[f"{assignment.user_id}_{assignment.experiment_id}"] = assignment
    
    async def _get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        """Get experiment from database (placeholder)"""
        return self.experiment_cache.get(experiment_id)
    
    async def _get_variant(self, experiment_id: str, variant_name: str) -> Optional[Variant]:
        """Get variant from database (placeholder)"""
        return None
    
    async def _get_user_assignment(self, user_id: int, experiment_id: str) -> Optional[UserAssignment]:
        """Get user assignment from database (placeholder)"""
        return self.user_assignments_cache.get(f"{user_id}_{experiment_id}")
    
    async def _user_matches_audience(self, user_id: int, target_audience: Dict[str, Any]) -> bool:
        """Check if user matches target audience criteria (placeholder)"""
        # In production, this would check user attributes against audience criteria
        return True
    
    async def _get_feature_flag_experiments(self, feature_name: str) -> List[Experiment]:
        """Get feature flag experiments (placeholder)"""
        return []

# Global instance
ab_testing_framework = ABTestingFramework()
