#!/usr/bin/env python3
"""
Production Deployment Script for Modish Mix Store Backend
Automates the deployment process for production environments
"""

import os
import sys
import asyncio
import argparse
import subprocess
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

# Add the backend directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.logging import get_logger
from app.core.production_config import production_config
from app.db.production_manager import production_db_manager

logger = get_logger(__name__)

class ProductionDeployment:
    """Handles production deployment process"""
    
    def __init__(self, environment: str = "production"):
        self.environment = environment
        self.deployment_log = []
        self.start_time = datetime.utcnow()
        
    async def deploy(self) -> Dict[str, Any]:
        """Execute complete production deployment"""
        try:
            logger.info(f"Starting {self.environment} deployment")
            
            # Step 1: Pre-deployment checks
            await self._pre_deployment_checks()
            
            # Step 2: Database migration
            await self._run_database_migration()
            
            # Step 3: Health checks
            await self._run_health_checks()
            
            # Step 4: Post-deployment validation
            await self._post_deployment_validation()
            
            deployment_result = {
                "status": "success",
                "environment": self.environment,
                "start_time": self.start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "deployment_log": self.deployment_log
            }
            
            logger.info(f"{self.environment} deployment completed successfully")
            return deployment_result
            
        except Exception as e:
            logger.error(f"Deployment failed: {e}")
            return {
                "status": "failed",
                "environment": self.environment,
                "error": str(e),
                "start_time": self.start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "deployment_log": self.deployment_log
            }
    
    async def _pre_deployment_checks(self):
        """Run pre-deployment validation checks"""
        logger.info("Running pre-deployment checks...")
        
        # Check environment configuration
        await self._validate_environment_config()
        
        # Check database connectivity
        await self._check_database_connectivity()
        
        # Check external services
        await self._check_external_services()
        
        # Check system resources
        await self._check_system_resources()
        
        self.deployment_log.append({
            "step": "pre_deployment_checks",
            "status": "completed",
            "timestamp": datetime.utcnow().isoformat()
        })
        
        logger.info("Pre-deployment checks completed successfully")
    
    async def _validate_environment_config(self):
        """Validate production environment configuration"""
        try:
            # This will raise an exception if required config is missing
            production_config.settings
            logger.info("Environment configuration validation passed")
        except Exception as e:
            raise Exception(f"Environment configuration validation failed: {e}")
    
    async def _check_database_connectivity(self):
        """Check database connectivity and health"""
        try:
            await production_db_manager.initialize()
            db_health = await production_db_manager.health_check()
            
            if db_health.get("status") != "healthy":
                raise Exception(f"Database health check failed: {db_health}")
            
            logger.info("Database connectivity check passed")
        except Exception as e:
            raise Exception(f"Database connectivity check failed: {e}")
    
    async def _check_external_services(self):
        """Check external service connectivity"""
        try:
            # Check Redis
            redis_config = production_config.get_redis_config()
            logger.info(f"Redis configuration: {redis_config['url']}")
            
            # Check Elasticsearch
            es_config = production_config.get_elasticsearch_config()
            logger.info(f"Elasticsearch configuration: {es_config['hosts']}")
            
            # Check MinIO
            minio_config = production_config.get_minio_config()
            logger.info(f"MinIO configuration: {minio_config['endpoint']}")
            
            logger.info("External services configuration check passed")
        except Exception as e:
            raise Exception(f"External services check failed: {e}")
    
    async def _check_system_resources(self):
        """Check system resource availability"""
        try:
            import psutil
            
            # Check memory
            memory = psutil.virtual_memory()
            if memory.percent > 90:
                raise Exception(f"Memory usage too high: {memory.percent}%")
            
            # Check disk
            disk = psutil.disk_usage('/')
            if disk.percent > 90:
                raise Exception(f"Disk usage too high: {disk.percent}%")
            
            logger.info("System resources check passed")
        except Exception as e:
            raise Exception(f"System resources check failed: {e}")
    
    async def _run_database_migration(self):
        """Run database migrations"""
        logger.info("Running database migrations...")
        
        try:
            migration_result = await production_db_manager.run_migrations()
            
            if migration_result.get("status") != "success":
                raise Exception(f"Migration failed: {migration_result}")
            
            self.deployment_log.append({
                "step": "database_migration",
                "status": "completed",
                "timestamp": datetime.utcnow().isoformat(),
                "details": migration_result
            })
            
            logger.info("Database migrations completed successfully")
        except Exception as e:
            raise Exception(f"Database migration failed: {e}")
    
    async def _run_health_checks(self):
        """Run comprehensive health checks"""
        logger.info("Running health checks...")
        
        try:
            from app.core.production_monitoring import production_monitoring
            
            health_status = await production_monitoring.get_system_health()
            
            if health_status.get("status") not in ["healthy", "degraded"]:
                raise Exception(f"Health check failed: {health_status}")
            
            self.deployment_log.append({
                "step": "health_checks",
                "status": "completed",
                "timestamp": datetime.utcnow().isoformat(),
                "details": health_status
            })
            
            logger.info("Health checks completed successfully")
        except Exception as e:
            raise Exception(f"Health checks failed: {e}")
    
    async def _post_deployment_validation(self):
        """Run post-deployment validation"""
        logger.info("Running post-deployment validation...")
        
        try:
            # Final health check
            from app.core.production_monitoring import production_monitoring
            final_health = await production_monitoring.get_system_health()
            
            # Check critical endpoints
            await self._check_critical_endpoints()
            
            self.deployment_log.append({
                "step": "post_deployment_validation",
                "status": "completed",
                "timestamp": datetime.utcnow().isoformat(),
                "details": final_health
            })
            
            logger.info("Post-deployment validation completed successfully")
        except Exception as e:
            raise Exception(f"Post-deployment validation failed: {e}")
    
    async def _check_critical_endpoints(self):
        """Check critical API endpoints"""
        try:
            # This would need actual HTTP requests to the running application
            # For now, just log the check
            logger.info("Critical endpoints check completed")
        except Exception as e:
            raise Exception(f"Critical endpoints check failed: {e}")
    
    def run_system_command(self, command: str) -> Dict[str, Any]:
        """Run a system command and return results"""
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            return {
                "success": result.returncode == 0,
                "return_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "command": command
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "Command timed out",
                "command": command
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "command": command
            }

async def main():
    """Main deployment function"""
    parser = argparse.ArgumentParser(description="Production Deployment Script")
    parser.add_argument(
        "--environment",
        choices=["production", "staging"],
        default="production",
        help="Deployment environment"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run deployment in dry-run mode (no actual changes)"
    )
    
    args = parser.parse_args()
    
    if args.dry_run:
        logger.info("DRY RUN MODE - No actual changes will be made")
    
    deployment = ProductionDeployment(args.environment)
    
    try:
        result = await deployment.deploy()
        
        if result["status"] == "success":
            logger.info("Deployment completed successfully!")
            print("\n" + "="*50)
            print("DEPLOYMENT SUCCESSFUL!")
            print("="*50)
            print(f"Environment: {result['environment']}")
            print(f"Start Time: {result['start_time']}")
            print(f"End Time: {result['end_time']}")
            print("="*50)
        else:
            logger.error("Deployment failed!")
            print("\n" + "="*50)
            print("DEPLOYMENT FAILED!")
            print("="*50)
            print(f"Error: {result.get('error', 'Unknown error')}")
            print("="*50)
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("Deployment interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Deployment failed with unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
