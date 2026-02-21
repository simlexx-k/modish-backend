"""
Monitoring and health check system for Modish Mix Store Backend API
"""

import asyncio
import time
import psutil
import logging
from typing import Dict, Any, List, Optional, Callable, Awaitable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import json
import statistics

from app.core.config import settings
from app.core.performance import connection_pool, cache_manager

logger = logging.getLogger(__name__)

class HealthStatus(Enum):
    """Health status enumeration"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

@dataclass
class HealthCheck:
    """Individual health check result"""
    name: str
    status: HealthStatus
    message: str
    details: Optional[Dict[str, Any]] = None
    response_time: Optional[float] = None
    last_check: Optional[datetime] = None
    error: Optional[str] = None

@dataclass
class SystemMetrics:
    """System performance metrics"""
    cpu_percent: float
    memory_percent: float
    disk_usage_percent: float
    network_io: Dict[str, float]
    process_count: int
    uptime: float
    timestamp: datetime

@dataclass
class ApplicationMetrics:
    """Application performance metrics"""
    request_count: int
    error_count: int
    average_response_time: float
    active_connections: int
    cache_hit_rate: float
    database_pool_stats: Dict[str, Any]
    timestamp: datetime

class HealthChecker:
    """Application health checker"""
    
    def __init__(self):
        self.health_checks: Dict[str, Callable[[], Awaitable[HealthCheck]]] = {}
        self.last_health_check: Optional[datetime] = None
        self.health_history: List[Dict[str, Any]] = []
        self.max_history_size = 100
    
    def register_health_check(self, name: str, check_func: Callable[[], Awaitable[HealthCheck]]) -> None:
        """Register a health check function"""
        self.health_checks[name] = check_func
        logger.info(f"Registered health check: {name}")
    
    async def run_health_checks(self) -> Dict[str, Any]:
        """Run all registered health checks"""
        start_time = time.time()
        results = {}
        overall_status = HealthStatus.HEALTHY
        
        logger.info("Starting health checks...")
        
        for name, check_func in self.health_checks.items():
            try:
                check_start = time.time()
                result = await check_func()
                check_time = time.time() - check_start
                
                # Update response time
                result.response_time = check_time
                result.last_check = datetime.utcnow()
                
                results[name] = asdict(result)
                
                # Determine overall status
                if result.status == HealthStatus.UNHEALTHY:
                    overall_status = HealthStatus.UNHEALTHY
                elif result.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                    overall_status = HealthStatus.DEGRADED
                
                logger.debug(f"Health check {name}: {result.status.value}")
                
            except Exception as e:
                logger.error(f"Health check {name} failed: {e}")
                error_result = HealthCheck(
                    name=name,
                    status=HealthStatus.UNHEALTHY,
                    message="Health check failed",
                    error=str(e),
                    last_check=datetime.utcnow()
                )
                results[name] = asdict(error_result)
                overall_status = HealthStatus.UNHEALTHY
        
        total_time = time.time() - start_time
        self.last_health_check = datetime.utcnow()
        
        # Store health check history
        health_summary = {
            "overall_status": overall_status.value,
            "total_checks": len(results),
            "execution_time": total_time,
            "timestamp": self.last_health_check.isoformat(),
            "checks": results
        }
        
        self.health_history.append(health_summary)
        if len(self.health_history) > self.max_history_size:
            self.health_history.pop(0)
        
        logger.info(f"Health checks completed in {total_time:.3f}s. Overall status: {overall_status.value}")
        
        return health_summary
    
    def get_health_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent health check history"""
        return self.health_history[-limit:] if self.health_history else []
    
    def get_overall_health(self) -> HealthStatus:
        """Get overall health status based on last check"""
        if not self.health_history:
            return HealthStatus.UNKNOWN
        
        latest = self.health_history[-1]
        return HealthStatus(latest["overall_status"])

class SystemMonitor:
    """System resource monitoring"""
    
    def __init__(self):
        self.metrics_history: List[SystemMetrics] = []
        self.max_history_size = 100
        self.monitoring_interval = 60  # seconds
    
    async def collect_system_metrics(self) -> SystemMetrics:
        """Collect current system metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_usage_percent = disk.percent
            
            # Network I/O
            network = psutil.net_io_counters()
            network_io = {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv
            }
            
            # Process count
            process_count = len(psutil.pids())
            
            # Uptime
            uptime = time.time() - psutil.boot_time()
            
            metrics = SystemMetrics(
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                disk_usage_percent=disk_usage_percent,
                network_io=network_io,
                process_count=process_count,
                uptime=uptime,
                timestamp=datetime.utcnow()
            )
            
            # Store in history
            self.metrics_history.append(metrics)
            if len(self.metrics_history) > self.max_history_size:
                self.metrics_history.pop(0)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to collect system metrics: {e}")
            # Return default metrics
            return SystemMetrics(
                cpu_percent=0.0,
                memory_percent=0.0,
                disk_usage_percent=0.0,
                network_io={},
                process_count=0,
                uptime=0.0,
                timestamp=datetime.utcnow()
            )
    
    def get_metrics_summary(self, hours: int = 1) -> Dict[str, Any]:
        """Get metrics summary for the specified time period"""
        if not self.metrics_history:
            return {}
        
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        recent_metrics = [
            m for m in self.metrics_history 
            if m.timestamp > cutoff_time
        ]
        
        if not recent_metrics:
            return {}
        
        # Calculate averages
        cpu_values = [m.cpu_percent for m in recent_metrics]
        memory_values = [m.memory_percent for m in recent_metrics]
        disk_values = [m.disk_usage_percent for m in recent_metrics]
        
        summary = {
            "period_hours": hours,
            "sample_count": len(recent_metrics),
            "cpu": {
                "average": statistics.mean(cpu_values),
                "min": min(cpu_values),
                "max": max(cpu_values),
                "current": recent_metrics[-1].cpu_percent
            },
            "memory": {
                "average": statistics.mean(memory_values),
                "min": min(memory_values),
                "max": max(memory_values),
                "current": recent_metrics[-1].memory_percent
            },
            "disk": {
                "average": statistics.mean(disk_values),
                "min": min(disk_values),
                "max": max(disk_values),
                "current": recent_metrics[-1].disk_usage_percent
            },
            "processes": {
                "current": recent_metrics[-1].process_count
            },
            "uptime_hours": recent_metrics[-1].uptime / 3600
        }
        
        return summary

class ApplicationMonitor:
    """Application performance monitoring"""
    
    def __init__(self):
        self.request_metrics: Dict[str, List[float]] = {
            "response_times": [],
            "request_counts": [],
            "error_counts": []
        }
        self.max_metrics_history = 1000
        self.metrics_lock = asyncio.Lock()
    
    async def record_request(self, response_time: float, is_error: bool = False) -> None:
        """Record request metrics"""
        async with self.metrics_lock:
            # Record response time
            self.request_metrics["response_times"].append(response_time)
            if len(self.request_metrics["response_times"]) > self.max_metrics_history:
                self.request_metrics["response_times"].pop(0)
            
            # Record request count
            self.request_metrics["request_counts"].append(1)
            if len(self.request_metrics["request_counts"]) > self.max_metrics_history:
                self.request_metrics["request_counts"].pop(0)
            
            # Record error count
            error_count = 1 if is_error else 0
            self.request_metrics["error_counts"].append(error_count)
            if len(self.request_metrics["error_counts"]) > self.max_metrics_history:
                self.request_metrics["error_counts"].pop(0)
    
    async def get_application_metrics(self) -> ApplicationMetrics:
        """Get current application metrics"""
        async with self.metrics_lock:
            # Calculate metrics from recent data
            recent_response_times = self.request_metrics["response_times"][-100:]  # Last 100 requests
            recent_requests = self.request_metrics["request_counts"][-100:]
            recent_errors = self.request_metrics["error_counts"][-100:]
            
            # Calculate averages
            avg_response_time = statistics.mean(recent_response_times) if recent_response_times else 0.0
            request_count = sum(recent_requests) if recent_requests else 0
            error_count = sum(recent_errors) if recent_errors else 0
            
            # Get cache stats
            cache_stats = cache_manager.get_stats()
            
            # Get database pool stats
            db_pool_stats = connection_pool.pool_stats if connection_pool.pool_stats else {}
            
            return ApplicationMetrics(
                request_count=request_count,
                error_count=error_count,
                average_response_time=avg_response_time,
                active_connections=db_pool_stats.get("checked_out", 0),
                cache_hit_rate=cache_stats.get("hit_rate", 0.0),
                database_pool_stats=db_pool_stats,
                timestamp=datetime.utcnow()
            )
    
    def get_performance_summary(self, minutes: int = 5) -> Dict[str, Any]:
        """Get performance summary for the specified time period"""
        # This would calculate metrics over a time window
        # For now, return current metrics
        return {
            "period_minutes": minutes,
            "current_metrics": "Use get_application_metrics() for real-time data"
        }

# Predefined health checks
async def database_health_check() -> HealthCheck:
    """Check database connectivity"""
    try:
        start_time = time.time()
        
        # Try to get a database session
        session = await connection_pool.get_session()
        await session.close()
        
        response_time = time.time() - start_time
        
        return HealthCheck(
            name="database",
            status=HealthStatus.HEALTHY,
            message="Database connection successful",
            details={"response_time": response_time},
            response_time=response_time
        )
        
    except Exception as e:
        return HealthCheck(
            name="database",
            status=HealthStatus.UNHEALTHY,
            message="Database connection failed",
            error=str(e)
        )

async def cache_health_check() -> HealthCheck:
    """Check cache system health"""
    try:
        start_time = time.time()
        
        # Test cache operations
        test_key = "health_check_test"
        test_value = "test_data"
        
        await cache_manager.set(test_key, test_value, ttl=10)
        retrieved_value = await cache_manager.get(test_key)
        await cache_manager.delete(test_key)
        
        response_time = time.time() - start_time
        
        if retrieved_value == test_value:
            return HealthCheck(
                name="cache",
                status=HealthStatus.HEALTHY,
                message="Cache system operational",
                details={"response_time": response_time},
                response_time=response_time
            )
        else:
            return HealthCheck(
                name="cache",
                status=HealthStatus.DEGRADED,
                message="Cache system partially operational",
                details={"response_time": response_time},
                response_time=response_time
            )
            
    except Exception as e:
        return HealthCheck(
            name="cache",
            status=HealthStatus.UNHEALTHY,
            message="Cache system failed",
            error=str(e)
        )

async def system_resources_health_check() -> HealthCheck:
    """Check system resource usage"""
    try:
        # Get current system metrics
        monitor = SystemMonitor()
        metrics = await monitor.collect_system_metrics()
        
        # Determine health status based on thresholds
        status = HealthStatus.HEALTHY
        warnings = []
        
        if metrics.cpu_percent > 80:
            status = HealthStatus.DEGRADED
            warnings.append(f"High CPU usage: {metrics.cpu_percent:.1f}%")
        
        if metrics.memory_percent > 85:
            status = HealthStatus.DEGRADED
            warnings.append(f"High memory usage: {metrics.memory_percent:.1f}%")
        
        if metrics.disk_usage_percent > 90:
            status = HealthStatus.UNHEALTHY
            warnings.append(f"Critical disk usage: {metrics.disk_usage_percent:.1f}%")
        
        message = "System resources normal"
        if warnings:
            message = "; ".join(warnings)
            if status == HealthStatus.UNHEALTHY:
                status = HealthStatus.UNHEALTHY
            elif status == HealthStatus.HEALTHY:
                status = HealthStatus.DEGRADED
        
        return HealthCheck(
            name="system_resources",
            status=status,
            message=message,
            details={
                "cpu_percent": metrics.cpu_percent,
                "memory_percent": metrics.memory_percent,
                "disk_usage_percent": metrics.disk_usage_percent,
                "process_count": metrics.process_count
            }
        )
        
    except Exception as e:
        return HealthCheck(
            name="system_resources",
            status=HealthStatus.UNKNOWN,
            message="Unable to check system resources",
            error=str(e)
        )

# Global monitoring instances
health_checker = HealthChecker()
system_monitor = SystemMonitor()
application_monitor = ApplicationMonitor()

# Register default health checks
health_checker.register_health_check("database", database_health_check)
health_checker.register_health_check("cache", cache_health_check)
health_checker.register_health_check("system_resources", system_resources_health_check)

async def start_monitoring() -> None:
    """Start background monitoring tasks"""
    logger.info("Starting monitoring services...")
    
    try:
        # Start periodic health checks in the current async context
        # Use asyncio.create_task with proper error handling
        health_task = asyncio.create_task(periodic_health_checks())
        health_task.add_done_callback(lambda t: logger.error(f"Health checks task failed: {t.exception()}") if t.exception() else None)
        
        # Start periodic system metrics collection
        system_task = asyncio.create_task(periodic_system_monitoring())
        system_task.add_done_callback(lambda t: logger.error(f"System monitoring task failed: {t.exception()}") if t.exception() else None)
        
        logger.info("Monitoring services started")
    except Exception as e:
        logger.error(f"Failed to start monitoring services: {e}")
        raise

async def periodic_health_checks() -> None:
    """Run health checks periodically"""
    while True:
        try:
            await asyncio.sleep(300)  # Every 5 minutes
            await health_checker.run_health_checks()
        except asyncio.CancelledError:
            logger.info("Health checks task cancelled")
            break
        except Exception as e:
            logger.error(f"Periodic health checks failed: {e}")
            # Continue running instead of crashing
            await asyncio.sleep(60)  # Wait a bit before retrying

async def periodic_system_monitoring() -> None:
    """Collect system metrics periodically"""
    while True:
        try:
            await asyncio.sleep(60)  # Every minute
            await system_monitor.collect_system_metrics()
        except asyncio.CancelledError:
            logger.info("System monitoring task cancelled")
            break
        except Exception as e:
            logger.error(f"Periodic system monitoring failed: {e}")
            # Continue running instead of crashing
            await asyncio.sleep(30)  # Wait a bit before retrying
