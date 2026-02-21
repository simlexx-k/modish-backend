"""
A/B Testing API Endpoints
Provides experiment management and feature flags
"""
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from fastapi.responses import JSONResponse
from datetime import datetime
from app.core.logging import get_logger
from app.core.ab_testing import (
    ab_testing_framework, 
    ExperimentType, 
    ExperimentStatus,
    VariantType
)
from app.api.deps import get_current_user, get_current_admin_user
from app.models.user import User

logger = get_logger(__name__)

router = APIRouter()

@router.post("/experiments", response_model=Dict[str, Any])
async def create_experiment(
    name: str = Body(..., description="Experiment name"),
    description: str = Body(..., description="Experiment description"),
    experiment_type: str = Body(..., description="Experiment type"),
    variants: List[Dict[str, Any]] = Body(..., description="Experiment variants"),
    traffic_split: Dict[str, float] = Body(..., description="Traffic split percentages"),
    target_audience: Dict[str, Any] = Body(default={}, description="Target audience criteria"),
    goals: List[str] = Body(default=[], description="Conversion goals"),
    start_date: str = Body(..., description="Start date (ISO format)"),
    end_date: Optional[str] = Body(None, description="End date (ISO format)"),
    current_admin_user: User = Depends(get_current_admin_user)
):
    """
    Create a new A/B test experiment (Admin only)
    """
    try:
        # Validate experiment type
        try:
            exp_type = ExperimentType(experiment_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid experiment type. Must be one of: {[e.value for e in ExperimentType]}"
            )
        
        # Parse dates
        try:
            start_dt = datetime.fromisoformat(start_date)
            end_dt = datetime.fromisoformat(end_date) if end_date else None
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)"
            )
        
        # Validate variants
        if not variants or len(variants) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least 2 variants are required"
            )
        
        # Validate variant names in traffic split
        variant_names = [v["name"] for v in variants]
        for name in traffic_split.keys():
            if name not in variant_names:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Variant '{name}' in traffic split not found in variants"
                )
        
        result = await ab_testing_framework.create_experiment(
            name=name,
            description=description,
            experiment_type=exp_type,
            variants=variants,
            traffic_split=traffic_split,
            target_audience=target_audience,
            goals=goals,
            start_date=start_dt,
            end_date=end_dt,
            created_by=current_admin_user.id
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"]
            )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating experiment: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create experiment"
        )

@router.get("/feature-flags/{feature_name}", response_model=Dict[str, Any])
async def get_feature_flag(
    feature_name: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get a feature flag value for the current user
    """
    try:
        feature_value = await ab_testing_framework.get_feature_flag(
            user_id=current_user.id,
            feature_name=feature_name,
            default_value=False
        )
        
        return {
            "feature_name": feature_name,
            "user_id": current_user.id,
            "enabled": feature_value,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting feature flag {feature_name} for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get feature flag"
        )

@router.get("/experiments/{experiment_id}/variant", response_model=Dict[str, Any])
async def get_user_variant(
    experiment_id: str,
    force_variant: Optional[str] = Query(None, description="Force specific variant (admin only)"),
    current_user: User = Depends(get_current_user)
):
    """
    Get the variant assigned to the current user for an experiment
    """
    try:
        # Check if user is admin for force variant
        if force_variant and not current_user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required to force variant"
            )
        
        variant_name = await ab_testing_framework.get_user_variant(
            user_id=current_user.id,
            experiment_id=experiment_id,
            force_variant=force_variant
        )
        
        if not variant_name:
            return {"message": "No variant assigned for this experiment"}
        
        return {
            "experiment_id": experiment_id,
            "user_id": current_user.id,
            "variant_name": variant_name,
            "assigned_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user variant for {current_user.id} in {experiment_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user variant"
        )
