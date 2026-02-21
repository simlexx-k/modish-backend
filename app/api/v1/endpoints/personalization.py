"""
Personalization API Endpoints
Provides product recommendations and dynamic pricing
"""
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from fastapi.responses import JSONResponse
from app.core.logging import get_logger
from app.core.personalization import personalization_engine, RecommendationResult
from app.api.deps import get_current_user
from app.models.user import User

logger = get_logger(__name__)

router = APIRouter()

@router.get("/recommendations/user", response_model=List[Dict[str, Any]])
async def get_user_recommendations(
    limit: int = Query(default=10, ge=1, le=50, description="Number of recommendations to return"),
    include_reasons: bool = Query(default=True, description="Include recommendation reasons"),
    current_user: User = Depends(get_current_user)
):
    """
    Get personalized product recommendations for the current user
    """
    try:
        recommendations = await personalization_engine.get_user_recommendations(
            user_id=current_user.id,
            limit=limit,
            include_reasons=include_reasons
        )
        
        # Convert to response format
        response = []
        for rec in recommendations:
            response.append({
                "product_id": rec.product_id,
                "score": rec.score,
                "reason": rec.reason,
                "confidence": rec.confidence,
                "category": rec.category,
                "price": rec.price
            })
        
        return response
        
    except Exception as e:
        logger.error(f"Error getting user recommendations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get recommendations"
        )

@router.get("/recommendations/product/{product_id}", response_model=List[Dict[str, Any]])
async def get_product_recommendations(
    product_id: int,
    limit: int = Query(default=10, ge=1, le=50, description="Number of recommendations to return")
):
    """
    Get similar products for a given product
    """
    try:
        recommendations = await personalization_engine.get_product_recommendations(
            product_id=product_id,
            limit=limit
        )
        
        # Convert to response format
        response = []
        for rec in recommendations:
            response.append({
                "product_id": rec.product_id,
                "score": rec.score,
                "reason": rec.reason,
                "confidence": rec.confidence,
                "category": rec.category,
                "price": rec.price
            })
        
        return response
        
    except Exception as e:
        logger.error(f"Error getting product recommendations for {product_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get product recommendations"
        )

@router.get("/pricing/dynamic/{product_id}", response_model=Dict[str, Any])
async def get_dynamic_pricing(
    product_id: int,
    user_id: Optional[int] = Query(None, description="User ID for personalized pricing"),
    context: Optional[str] = Query(None, description="JSON string with pricing context")
):
    """
    Get dynamic pricing recommendations for a product
    """
    try:
        # Parse context if provided
        pricing_context = None
        if context:
            try:
                import json
                pricing_context = json.loads(context)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid context JSON format"
                )
        
        pricing_data = await personalization_engine.get_dynamic_pricing(
            product_id=product_id,
            user_id=user_id,
            context=pricing_context
        )
        
        if "error" in pricing_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=pricing_data["error"]
            )
        
        return pricing_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting dynamic pricing for product {product_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get dynamic pricing"
        )

@router.post("/behavior/track")
async def track_user_behavior(
    action: str = Query(..., description="User action to track"),
    data: Dict[str, Any] = Body(..., description="Action data"),
    current_user: User = Depends(get_current_user)
):
    """
    Track user behavior for personalization
    """
    try:
        success = await personalization_engine.track_user_behavior(
            user_id=current_user.id,
            action=action,
            data=data
        )
        
        if success:
            return {"status": "success", "message": "Behavior tracked successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to track behavior"
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error tracking user behavior: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to track behavior"
        )

@router.get("/insights/user/{user_id}", response_model=Dict[str, Any])
async def get_user_insights(
    user_id: int,
    current_user: User = Depends(get_current_user)
):
    """
    Get user behavior insights (admin only)
    """
    try:
        # Check if current user is admin
        if not current_user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access required"
            )
        
        # Get user behavior data
        behavior = await personalization_engine._get_user_behavior(user_id)
        
        if not behavior:
            return {"message": "No behavior data available for this user"}
        
        return {
            "user_id": user_id,
            "product_views_count": len(behavior.product_views),
            "cart_adds_count": len(behavior.cart_adds),
            "purchases_count": len(behavior.purchases),
            "search_queries_count": len(behavior.search_queries),
            "category_preferences": behavior.category_preferences,
            "price_range": behavior.price_range,
            "last_activity": behavior.last_activity.isoformat(),
            "session_duration": behavior.session_duration,
            "bounce_rate": behavior.bounce_rate
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user insights for {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user insights"
        )
