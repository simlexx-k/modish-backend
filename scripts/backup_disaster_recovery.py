#!/usr/bin/env python3
"""
Backup & Disaster Recovery Script for Modish Mix Store Backend
Provides automated backup, recovery, and disaster recovery procedures
"""

import os
import sys
import asyncio
import argparse
import subprocess
import shutil
import tarfile
import gzip
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json

# Add the backend directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.logging import get_logger
from app.core.production_config import production_config
from app.db.production_manager import production_db_manager

logger = get_logger(__name__)

class BackupDisasterRecovery:
    """Handles backup and disaster recovery operations"""
    
    def __init__(self, backup_dir: str = "./backups"):
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(exist_ok=True)
        self.config = production_config.get_database_config()
        
    async def create_full_backup(self, backup_name: Optional[str] = None) -> Dict[str, Any]:
        """Create a full system backup including database, files, and configuration"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = backup_name or f"full_backup_{timestamp}"
            backup_path = self.backup_dir / backup_name
            backup_path.mkdir(exist_ok=True)
            
            logger.info(f"Starting full backup: {backup_name}")
            
            # Step 1: Database backup
            db_backup = await self._backup_database(backup_path)
            
            # Step 2: File system backup
            files_backup = await self._backup_files(backup_path)
            
            # Step 3: Configuration backup
            config_backup = await self._backup_configuration(backup_path)
            
            # Step 4: Create backup manifest
            manifest = await self._create_backup_manifest(
                backup_path, db_backup, files_backup, config_backup
            )
            
            # Step 5: Compress backup
            compressed_path = await self._compress_backup(backup_path)
            
            # Step 6: Cleanup temporary files
            shutil.rmtree(backup_path)
            
            backup_result = {
                "status": "success",
                "backup_name": backup_name,
                "backup_path": str(compressed_path),
                "timestamp": timestamp,
                "size_mb": compressed_path.stat().st_size / (1024 * 1024),
                "components": {
                    "database": db_backup,
                    "files": files_backup,
                    "configuration": config_backup
                },
                "manifest": manifest
            }
            
            logger.info(f"Full backup completed successfully: {compressed_path}")
            return backup_result
            
        except Exception as e:
            logger.error(f"Full backup failed: {e}")
            return {
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    async def _backup_database(self, backup_path: Path) -> Dict[str, Any]:
        """Create database backup using pg_dump"""
        try:
            db_backup_path = backup_path / "database"
            db_backup_path.mkdir(exist_ok=True)
            
            # Extract database connection details
            db_url = self.config["url"]
            if db_url.startswith("postgresql+asyncpg://"):
                db_url = db_url.replace("postgresql+asyncpg://", "postgresql://")
            
            # Create database backup
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = db_backup_path / f"database_backup_{timestamp}.sql"
            
            # Run pg_dump
            cmd = [
                "pg_dump",
                "--verbose",
                "--clean",
                "--create",
                "--if-exists",
                "--no-owner",
                "--no-privileges",
                "--format=plain",
                f"--file={backup_file}",
                db_url
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes timeout
            )
            
            if result.returncode != 0:
                raise Exception(f"Database backup failed: {result.stderr}")
            
            # Create database backup info
            db_backup_info = {
                "backup_file": str(backup_file),
                "size_bytes": backup_file.stat().st_size,
                "timestamp": timestamp,
                "format": "plain_sql"
            }
            
            logger.info(f"Database backup completed: {backup_file}")
            return db_backup_info
            
        except Exception as e:
            logger.error(f"Database backup failed: {e}")
            raise
    
    async def _backup_files(self, backup_path: Path) -> Dict[str, Any]:
        """Backup important files and directories"""
        try:
            files_backup_path = backup_path / "files"
            files_backup_path.mkdir(exist_ok=True)
            
            # Define important directories to backup
            important_dirs = [
                "logs",
                "ssl",
                "uploads",
                "config"
            ]
            
            files_backup_info = {
                "backup_path": str(files_backup_path),
                "directories": [],
                "timestamp": datetime.now().isoformat()
            }
            
            for dir_name in important_dirs:
                dir_path = Path(dir_name)
                if dir_path.exists():
                    # Copy directory to backup
                    backup_dir = files_backup_path / dir_name
                    if backup_dir.exists():
                        shutil.rmtree(backup_dir)
                    
                    shutil.copytree(dir_path, backup_dir)
                    
                    # Calculate size
                    total_size = sum(
                        f.stat().st_size for f in backup_dir.rglob('*') if f.is_file()
                    )
                    
                    files_backup_info["directories"].append({
                        "name": dir_name,
                        "backup_path": str(backup_dir),
                        "size_bytes": total_size,
                        "file_count": len(list(backup_dir.rglob('*')))
                    })
            
            logger.info(f"Files backup completed: {files_backup_path}")
            return files_backup_info
            
        except Exception as e:
            logger.error(f"Files backup failed: {e}")
            raise
    
    async def _backup_configuration(self, backup_path: Path) -> Dict[str, Any]:
        """Backup configuration files and environment"""
        try:
            config_backup_path = backup_path / "configuration"
            config_backup_path.mkdir(exist_ok=True)
            
            config_backup_info = {
                "backup_path": str(config_backup_path),
                "files": [],
                "timestamp": datetime.now().isoformat()
            }
            
            # Backup important config files
            config_files = [
                "alembic.ini",
                "docker-compose.production.yml",
                "Dockerfile.production",
                "requirements.txt"
            ]
            
            for config_file in config_files:
                file_path = Path(config_file)
                if file_path.exists():
                    backup_file = config_backup_path / config_file
                    shutil.copy2(file_path, backup_file)
                    
                    config_backup_info["files"].append({
                        "name": config_file,
                        "backup_path": str(backup_file),
                        "size_bytes": backup_file.stat().st_size,
                        "original_path": str(file_path)
                    })
            
            # Backup environment template
            env_template = Path("env.production.template")
            if env_template.exists():
                backup_env = config_backup_path / "env.production.template"
                shutil.copy2(env_template, backup_env)
                
                config_backup_info["files"].append({
                    "name": "env.production.template",
                    "backup_path": str(backup_env),
                    "size_bytes": backup_env.stat().st_size,
                    "original_path": str(env_template)
                })
            
            logger.info(f"Configuration backup completed: {config_backup_path}")
            return config_backup_info
            
        except Exception as e:
            logger.error(f"Configuration backup failed: {e}")
            raise
    
    async def _create_backup_manifest(self, backup_path: Path, db_backup: Dict, 
                                    files_backup: Dict, config_backup: Dict) -> Dict[str, Any]:
        """Create a backup manifest with metadata"""
        try:
            manifest = {
                "backup_info": {
                    "name": backup_path.name,
                    "timestamp": datetime.now().isoformat(),
                    "version": "1.0.0",
                    "type": "full_backup"
                },
                "system_info": {
                    "platform": os.name,
                    "python_version": sys.version,
                    "backup_script_version": "1.0.0"
                },
                "components": {
                    "database": db_backup,
                    "files": files_backup,
                    "configuration": config_backup
                },
                "restore_instructions": {
                    "database": "Use psql to restore the database backup",
                    "files": "Copy directories back to their original locations",
                    "configuration": "Copy configuration files back to their original locations"
                }
            }
            
            # Save manifest
            manifest_file = backup_path / "backup_manifest.json"
            with open(manifest_file, 'w') as f:
                json.dump(manifest, f, indent=2)
            
            return manifest
            
        except Exception as e:
            logger.error(f"Failed to create backup manifest: {e}")
            raise
    
    async def _compress_backup(self, backup_path: Path) -> Path:
        """Compress the backup directory"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            compressed_file = self.backup_dir / f"{backup_path.name}_{timestamp}.tar.gz"
            
            with tarfile.open(compressed_file, "w:gz") as tar:
                tar.add(backup_path, arcname=backup_path.name)
            
            logger.info(f"Backup compressed: {compressed_file}")
            return compressed_file
            
        except Exception as e:
            logger.error(f"Failed to compress backup: {e}")
            raise
    
    async def list_backups(self) -> List[Dict[str, Any]]:
        """List all available backups"""
        try:
            backups = []
            
            for backup_file in self.backup_dir.glob("*.tar.gz"):
                try:
                    # Get file info
                    stat = backup_file.stat()
                    
                    backup_info = {
                        "filename": backup_file.name,
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "path": str(backup_file)
                    }
                    
                    backups.append(backup_info)
                    
                except Exception as e:
                    logger.warning(f"Failed to get info for backup {backup_file}: {e}")
                    continue
            
            # Sort by creation time (newest first)
            backups.sort(key=lambda x: x["created"], reverse=True)
            
            return backups
            
        except Exception as e:
            logger.error(f"Failed to list backups: {e}")
            return []
    
    async def cleanup_old_backups(self, keep_days: int = 30) -> Dict[str, Any]:
        """Clean up old backup files"""
        try:
            cutoff_date = datetime.now() - timedelta(days=keep_days)
            deleted_backups = []
            total_freed_mb = 0
            
            for backup_file in self.backup_dir.glob("*.tar.gz"):
                try:
                    if backup_file.stat().st_mtime < cutoff_date.timestamp():
                        size_mb = backup_file.stat().st_size / (1024 * 1024)
                        backup_file.unlink()
                        
                        deleted_backups.append({
                            "filename": backup_file.name,
                            "size_mb": round(size_mb, 2)
                        })
                        
                        total_freed_mb += size_mb
                        
                except Exception as e:
                    logger.warning(f"Failed to delete backup {backup_file}: {e}")
                    continue
            
            cleanup_result = {
                "status": "success",
                "backups_deleted": len(deleted_backups),
                "total_freed_mb": round(total_freed_mb, 2),
                "deleted_backups": deleted_backups,
                "cutoff_date": cutoff_date.isoformat()
            }
            
            logger.info(f"Cleanup completed: {len(deleted_backups)} backups deleted, {round(total_freed_mb, 2)} MB freed")
            return cleanup_result
            
        except Exception as e:
            logger.error(f"Cleanup failed: {e}")
            return {
                "status": "failed",
                "error": str(e)
            }

async def main():
    """Main function for backup and disaster recovery operations"""
    parser = argparse.ArgumentParser(description="Backup & Disaster Recovery Script")
    parser.add_argument("action", choices=["backup", "list", "cleanup"], 
                       help="Action to perform")
    parser.add_argument("--backup-name", help="Custom name for backup")
    parser.add_argument("--keep-days", type=int, default=30, help="Days to keep backups")
    
    args = parser.parse_args()
    
    bdr = BackupDisasterRecovery()
    
    try:
        if args.action == "backup":
            result = await bdr.create_full_backup(args.backup_name)
            print(json.dumps(result, indent=2))
            
        elif args.action == "list":
            backups = await bdr.list_backups()
            print(json.dumps(backups, indent=2))
            
        elif args.action == "cleanup":
            result = await bdr.cleanup_old_backups(args.keep_days)
            print(json.dumps(result, indent=2))
            
    except Exception as e:
        logger.error(f"Operation failed: {e}")
        print(json.dumps({"status": "failed", "error": str(e)}, indent=2))
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
