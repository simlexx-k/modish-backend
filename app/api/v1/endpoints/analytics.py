"""
Analytics API endpoints for business intelligence and reporting
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import datetime

from app.db.session import get_async_session
from app.services.analytics_service import AnalyticsService
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()

@router.get("/dashboard")
async def get_dashboard_summary(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get comprehensive dashboard summary with key business metrics
    """
    try:
        analytics = await AnalyticsService.get_dashboard_summary(db, days)
        return {
            "success": True,
            "data": analytics,
            "message": "Dashboard summary retrieved successfully"
        }
    except Exception as e:
        logger.error(f"Error getting dashboard summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve dashboard summary"
        )

@router.get("/sales")
async def get_sales_analytics(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    currency: str = Query("KES", description="Currency for sales data"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get sales analytics and insights
    """
    try:
        # Parse dates if provided
        start_dt = None
        end_dt = None
        
        if start_date:
            try:
                start_dt = datetime.fromisoformat(start_date)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid start_date format. Use YYYY-MM-DD"
                )
        
        if end_date:
            try:
                end_dt = datetime.fromisoformat(end_date)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid end_date format. Use YYYY-MM-DD"
                )
        
        analytics = await AnalyticsService.get_sales_analytics(db, start_dt, end_dt, currency)
        return {
            "success": True,
            "data": analytics,
            "message": "Sales analytics retrieved successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting sales analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve sales analytics"
        )

@router.get("/customers")
async def get_customer_analytics(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get customer behavior and analytics
    """
    try:
        # Parse dates if provided
        start_dt = None
        end_dt = None
        
        if start_date:
            try:
                start_dt = datetime.fromisoformat(start_date)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid start_date format. Use YYYY-MM-DD"
                )
        
        if end_date:
            try:
                end_dt = datetime.fromisoformat(end_date)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid end_date format. Use YYYY-MM-DD"
                )
        
        analytics = await AnalyticsService.get_customer_analytics(db, start_dt, end_dt)
        return {
            "success": True,
            "data": analytics,
            "message": "Customer analytics retrieved successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting customer analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer analytics"
        )

@router.get("/reports/kra")
async def get_kra_compliance_report(
    month: int = Query(..., ge=1, le=12, description="Month (1-12)"),
    year: int = Query(..., ge=2020, le=2030, description="Year"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get KRA compliance report for VAT filing
    """
    try:
        report = await AnalyticsService.get_kra_compliance_report(db, month, year)
        return {
            "success": True,
            "data": report,
            "message": "KRA compliance report generated successfully"
        }
    except Exception as e:
        logger.error(f"Error generating KRA compliance report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate KRA compliance report"
        )

@router.get("/reports/export")
async def export_analytics_report(
    report_type: str = Query(..., description="Type of report to export"),
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    format: str = Query("json", description="Export format (json, csv)"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Export analytics report in specified format
    """
    try:
        # Parse dates
        try:
            start_dt = datetime.fromisoformat(start_date)
            end_dt = datetime.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date format. Use YYYY-MM-DD"
            )
        
        # Generate report based on type
        if report_type == "sales":
            data = await AnalyticsService.get_sales_analytics(db, start_dt, end_dt)
        elif report_type == "customers":
            data = await AnalyticsService.get_customer_analytics(db, start_dt, end_dt)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid report type. Supported: sales, customers"
            )
        
        # For now, return JSON. CSV export can be implemented later
        if format.lower() == "csv":
            # TODO: Implement CSV export
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="CSV export not yet implemented"
            )
        
        return {
            "success": True,
            "data": data,
            "export_info": {
                "type": report_type,
                "format": format,
                "start_date": start_date,
                "end_date": end_date,
                "exported_at": datetime.now().isoformat()
            },
            "message": f"{report_type.title()} report exported successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting analytics report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to export analytics report"
        )
