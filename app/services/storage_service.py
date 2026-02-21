"""
S3-compatible (MinIO) storage service utilities.
"""

from __future__ import annotations

import io
import os
from typing import Optional, Dict, Any, BinaryIO, Union
from datetime import timedelta

try:
    from minio import Minio
    from minio.error import S3Error
except Exception:  # pragma: no cover
    Minio = None  # type: ignore
    S3Error = Exception  # type: ignore


class StorageConfig:
    def __init__(self) -> None:
        self.endpoint = os.getenv("MINIO_ENDPOINT", "minio:9000")
        self.access_key = os.getenv("MINIO_ACCESS_KEY")
        self.secret_key = os.getenv("MINIO_SECRET_KEY")
        self.bucket = os.getenv("MINIO_BUCKET", "product-media")
        self.use_ssl = os.getenv("MINIO_USE_SSL", "false").lower() == "true"
        # Optional public base URL for serving (e.g., https://cdn.example.com)
        self.public_base_url = os.getenv("MINIO_PUBLIC_ENDPOINT")


class StorageService:
    """Thin wrapper over MinIO SDK for uploads and URLs."""

    def __init__(self, cfg: Optional[StorageConfig] = None) -> None:
        self.cfg = cfg or StorageConfig()
        if Minio is None:
            raise RuntimeError("minio package is not installed")
        self.client = Minio(
            self.cfg.endpoint,
            access_key=self.cfg.access_key,
            secret_key=self.cfg.secret_key,
            secure=self.cfg.use_ssl,
        )

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.cfg.bucket):
            self.client.make_bucket(self.cfg.bucket)

    def upload_fileobj(
        self,
        object_name: str,
        fileobj: BinaryIO,
        length: int,
        content_type: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> None:
        self.ensure_bucket()
        self.client.put_object(
            self.cfg.bucket,
            object_name,
            data=fileobj,
            length=length,
            content_type=content_type,
            metadata=metadata or {},
        )

    def generate_presigned_url(self, object_name: str, expiry_seconds: Union[int, float, timedelta] = 3600) -> str:
        """Return a presigned URL respecting optional public base URLs."""
        if isinstance(expiry_seconds, (int, float)):
            # MinIO expects a timedelta, convert seconds into timedelta manually
            expires = timedelta(seconds=float(expiry_seconds))
        elif isinstance(expiry_seconds, timedelta):
            expires = expiry_seconds
        else:
            raise ValueError("expiry_seconds must be int, float, or timedelta")

        signed_url = self.client.get_presigned_url(
            "GET", self.cfg.bucket, object_name, expires=expires
        )

        if not self.cfg.public_base_url:
            return signed_url

        from urllib.parse import urlparse, urlunparse

        base = self.cfg.public_base_url.rstrip("/")
        base_parts = urlparse(base)
        signed_parts = urlparse(signed_url)

        # Recreate path so callers can point to a reverse proxy / CDN while retaining signature
        path = "/".join(filter(None, [base_parts.path.rstrip("/"), object_name.lstrip("/")]))
        rebuilt = urlunparse((
            base_parts.scheme or signed_parts.scheme,
            base_parts.netloc or signed_parts.netloc,
            path,
            signed_parts.params,
            signed_parts.query,
            signed_parts.fragment,
        ))
        return rebuilt

    def delete_object(self, object_name: str) -> None:
        self.client.remove_object(self.cfg.bucket, object_name)

    def object_url(self, object_name: str) -> str:
        if self.cfg.public_base_url:
            return f"{self.cfg.public_base_url.rstrip('/')}/{object_name.lstrip('/')}"
        scheme = "https" if self.cfg.use_ssl else "http"
        return f"{scheme}://{self.cfg.endpoint}/{self.cfg.bucket}/{object_name}"
