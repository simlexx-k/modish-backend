"""M-Pesa STK Push integration service."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class MpesaGatewayError(Exception):
    """Raised when the M-Pesa gateway fails to process a request."""


@dataclass
class MpesaResponse:
    """Structured response for STK push initiation."""

    mode: str  # 'live' or 'simulated'
    status: str  # 'initiated', 'completed', 'failed'
    payload: Optional[Dict[str, Any]] = None


class MpesaService:
    """Service encapsulating M-Pesa STK Push interactions."""

    _token: Optional[str]
    _token_expiry: Optional[datetime]

    def __init__(self) -> None:
        self._token = None
        self._token_expiry = None
        self._session_timeout = 30.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def initiate_stk_push(
        self,
        *,
        payment_id: int,
        amount: float,
        phone_number: str,
        reference: str,
        description: str,
        callback_url: Optional[str] = None,
    ) -> MpesaResponse:
        """Trigger an STK push or simulate one if credentials are absent."""

        if not self._is_configured:
            logger.warning(
                "M-Pesa credentials not fully configured; simulating successful STK push"
            )
            return MpesaResponse(
                mode="simulated",
                status="completed",
                payload={
                    "message": "Simulated M-Pesa payment",
                    "payment_id": payment_id,
                },
            )

        try:
            token = await self._get_access_token()
            base_url = self._base_url
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            password = self._generate_password(timestamp)
            normalized_phone = self._normalize_phone(phone_number)
            callback = callback_url or settings.MPESA_CALLBACK_URL
            if not callback:
                callback = f"{self._default_callback_base}/api/v1/payments/mpesa/callback"

            payload = {
                "BusinessShortCode": self._short_code,
                "Password": password,
                "Timestamp": timestamp,
                "TransactionType": "CustomerPayBillOnline",
                "Amount": int(round(amount)),
                "PartyA": normalized_phone,
                "PartyB": self._short_code,
                "PhoneNumber": normalized_phone,
                "CallBackURL": callback,
                "AccountReference": reference[:12],
                "TransactionDesc": description[:64],
            }

            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=self._session_timeout) as client:
                response = await client.post(
                    f"{base_url}/mpesa/stkpush/v1/processrequest",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()

            logger.info(
                "M-Pesa STK push initiated",
                extra={
                    "payment_id": payment_id,
                    "checkout_request_id": data.get("CheckoutRequestID"),
                },
            )

            return MpesaResponse(mode="live", status="initiated", payload=data)
        except httpx.TimeoutException as exc:
            logger.error("M-Pesa request timed out", exc_info=exc)
            raise MpesaGatewayError("M-Pesa gateway timeout") from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text
            logger.error("M-Pesa HTTP error: %s", detail, exc_info=exc)
            raise MpesaGatewayError("M-Pesa gateway rejected the request") from exc
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Unexpected M-Pesa error", exc_info=exc)
            raise MpesaGatewayError("Unexpected M-Pesa error") from exc

    async def query_stk_status(self, *, checkout_request_id: str) -> MpesaResponse:
        """Query STK push status from M-Pesa."""
        if not self._is_configured:
            raise MpesaGatewayError("M-Pesa credentials are not configured")

        try:
            token = await self._get_access_token()
            base_url = self._base_url
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            password = self._generate_password(timestamp)

            payload = {
                "BusinessShortCode": self._short_code,
                "Password": password,
                "Timestamp": timestamp,
                "CheckoutRequestID": checkout_request_id,
            }
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=self._session_timeout) as client:
                response = await client.post(
                    f"{base_url}/mpesa/stkpushquery/v1/query",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()

            result_code = data.get("ResultCode")
            normalized_result_code: Optional[int] = None
            if result_code is not None:
                try:
                    normalized_result_code = int(str(result_code))
                except (TypeError, ValueError):
                    normalized_result_code = None

            if normalized_result_code == 0:
                mapped_status = "completed"
            elif normalized_result_code is None:
                mapped_status = "initiated"
            else:
                mapped_status = "failed"

            return MpesaResponse(mode="live", status=mapped_status, payload=data)
        except httpx.TimeoutException as exc:
            logger.error("M-Pesa STK query timed out", exc_info=exc)
            raise MpesaGatewayError("M-Pesa status query timeout") from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text
            logger.error("M-Pesa STK query HTTP error: %s", detail, exc_info=exc)
            raise MpesaGatewayError("M-Pesa status query failed") from exc
        except MpesaGatewayError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Unexpected M-Pesa STK query error", exc_info=exc)
            raise MpesaGatewayError("Unexpected M-Pesa status query error") from exc

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @property
    def _is_configured(self) -> bool:
        required = [
            self._consumer_key,
            self._consumer_secret,
            self._short_code,
            self._passkey,
        ]
        return all(required)

    @property
    def _consumer_key(self) -> str:
        return settings.MPESA_CONSUMER_KEY or ""

    @property
    def _consumer_secret(self) -> str:
        return settings.MPESA_CONSUMER_SECRET or ""

    @property
    def _short_code(self) -> str:
        # Support both SHORTCODE and BUSINESS_SHORT_CODE envs
        return (
            getattr(settings, "MPESA_BUSINESS_SHORT_CODE", None)
            or settings.MPESA_SHORTCODE
            or ""
        )

    @property
    def _passkey(self) -> str:
        return settings.MPESA_PASSKEY or ""

    @property
    def _base_url(self) -> str:
        if settings.MPESA_BASE_URL:
            return settings.MPESA_BASE_URL.rstrip("/")
        if settings.MPESA_ENVIRONMENT.lower() == "production":
            return "https://api.safaricom.co.ke"
        return "https://sandbox.safaricom.co.ke"

    @property
    def _default_callback_base(self) -> str:
        # Fallback to frontend base when API host is unknown
        base = getattr(settings, "BACKEND_BASE_URL", None)
        if base:
            return base.rstrip("/")
        return settings.FRONTEND_BASE_URL.rstrip("/")

    async def _get_access_token(self) -> str:
        if self._token and self._token_expiry and datetime.utcnow() < self._token_expiry:
            return self._token

        url = f"{self._base_url}/oauth/v1/generate?grant_type=client_credentials"
        auth = (self._consumer_key, self._consumer_secret)

        async with httpx.AsyncClient(timeout=self._session_timeout) as client:
            response = await client.get(url, auth=auth)
            response.raise_for_status()
            data = response.json()

        token = data.get("access_token")
        expires_in = int(data.get("expires_in", 0))
        if not token:
            raise MpesaGatewayError("Failed to obtain M-Pesa access token")

        self._token = token
        self._token_expiry = datetime.utcnow() + timedelta(seconds=max(expires_in - 60, 60))
        return token

    def _generate_password(self, timestamp: str) -> str:
        raw = f"{self._short_code}{self._passkey}{timestamp}"
        return base64.b64encode(raw.encode()).decode()

    @staticmethod
    def _normalize_phone(phone: str) -> str:
        digits = ''.join(filter(str.isdigit, phone))
        if digits.startswith('0'):
            return f"254{digits[1:]}"
        if digits.startswith('254'):
            return digits
        if digits.startswith('7'):
            return f"254{digits}"
        return digits


mpesa_service = MpesaService()

__all__ = ["MpesaService", "MpesaGatewayError", "MpesaResponse", "mpesa_service"]
