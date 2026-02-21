"""
WorkOS integration helpers for User Management OAuth flows
"""

from typing import Optional
from urllib.parse import urlencode

from app.core.config import settings


def build_authorization_url(
    state: Optional[str] = None,
    provider: Optional[str] = None,
    redirect_uri: Optional[str] = None,
) -> str:
    """Construct WorkOS User Management authorization URL (OAuth providers).

    Note: User Management OAuth does not use connection_id/organization_id.
    Pass a valid provider (e.g., 'GoogleOAuth' or 'MicrosoftOAuth').
    """
    base = "https://api.workos.com/user_management/authorize"

    params = {
        "client_id": settings.WORKOS_CLIENT_ID,
        "redirect_uri": redirect_uri or settings.WORKOS_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
    }
    if state:
        params["state"] = state
    if provider or settings.WORKOS_PROVIDER:
        params["provider"] = (provider or settings.WORKOS_PROVIDER)

    return f"{base}?{urlencode(params)}"


def is_workos_configured() -> bool:
    return bool(settings.WORKOS_API_KEY and settings.WORKOS_CLIENT_ID and settings.WORKOS_REDIRECT_URI)


def is_workos_sso_configured() -> bool:
    return bool(settings.WORKOS_API_KEY and settings.WORKOS_CLIENT_ID and settings.WORKOS_SSO_REDIRECT_URI)


def build_sso_authorization_url(
    state: Optional[str] = None,
    connection_id: Optional[str] = None,
    organization_id: Optional[str] = None,
    domain: Optional[str] = None,
    redirect_uri: Optional[str] = None,
) -> str:
    """Construct WorkOS SSO (SAML/OIDC) authorization URL.

    Requires at least one of: connection_id, organization_id, or domain.
    """
    base = "https://api.workos.com/sso/authorize"
    params = {
        "client_id": settings.WORKOS_CLIENT_ID,
        "redirect_uri": redirect_uri or settings.WORKOS_SSO_REDIRECT_URI,
        "response_type": "code",
    }
    if state:
        params["state"] = state
    if connection_id:
        params["connection_id"] = connection_id
    if organization_id:
        params["organization_id"] = organization_id
    if domain:
        params["domain"] = domain
    return f"{base}?{urlencode(params)}"
