"""
Authentication endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from passlib.context import CryptContext
from datetime import datetime, timedelta
from typing import Optional
import base64
import json
import secrets
import hashlib
from urllib.parse import urlparse
from jose import jwt, JWTError

from app.db.database import get_db
from app.models.user import User, UserPreferences
from app.schemas.user import UserCreate, UserLogin, UserResponse, UserLoginResponse, TokenRefresh, TokenRefreshResponse
from app.core.config import settings
from app.core.logging import get_logger
from app.services.workos_service import (
    is_workos_configured,
    is_workos_sso_configured,
)

# WorkOS v4 SDK (module API)
import workos
# Configure WorkOS API keys (v4 uses module-level config)
workos.api_key = settings.WORKOS_API_KEY or ""
workos.client_id = settings.WORKOS_CLIENT_ID or ""

# Detect WorkOS v5 global client
_workos_available = False
try:
    import workos  # type: ignore
    _workos_available = hasattr(workos, 'client') and hasattr(workos.client, 'UserManagement') and hasattr(workos.client, 'SSO')
except Exception:
    workos = None  # type: ignore
    _workos_available = False

router = APIRouter()
logger = get_logger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def _normalize_password_for_bcrypt(password: str) -> str:
    """Normalize passwords to avoid bcrypt's 72-byte input limit.

    bcrypt only uses the first 72 bytes. For longer inputs, use a deterministic
    SHA-256 prehash representation to keep verification stable and explicit.
    """
    password_bytes = password.encode("utf-8")
    if len(password_bytes) <= 72:
        return password
    digest = hashlib.sha256(password_bytes).hexdigest()
    return f"sha256${digest}"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError as exc:
        # Handle bcrypt 72-byte limit consistently for long passwords
        if "72 bytes" not in str(exc):
            raise
        normalized = _normalize_password_for_bcrypt(plain_password)
        return pwd_context.verify(normalized, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(_normalize_password_for_bcrypt(password))

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def create_refresh_token(data: dict) -> str:
    """Create a JWT refresh token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


async def _load_user_with_relations(db: AsyncSession, user_id: int) -> Optional[User]:
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.preferences),
            selectinload(User.addresses),
        )
        .where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    """Get current authenticated user"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        sub = payload.get("sub")
        try:
            user_id = int(sub)
        except (TypeError, ValueError):
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Get user from database
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise credentials_exception
    
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    
    return user


# =========================
# WorkOS OAuth Endpoints
# =========================

ALLOWED_OAUTH_PROVIDERS = {
    "GoogleOAuth",
    "MicrosoftOAuth",
    "AppleOAuth",
    "LinkedInOAuth",
    "GitHubOAuth",
}


@router.get("/workos/login")
async def workos_login(
    request: Request,
    provider: Optional[str] = Query(None, description="OAuth provider. One of: GoogleOAuth, MicrosoftOAuth, AppleOAuth, LinkedInOAuth, GitHubOAuth"),
    state: Optional[str] = Query(None),
    fb: Optional[str] = Query(None, description="Frontend base (origin) override for final redirect"),
):
    """Initiate WorkOS User Management OAuth login and redirect to WorkOS.

    For SSO (SAML/OIDC) with Connections/Organizations, use /auth/sso/login instead.
    """
    if not is_workos_configured():
        raise HTTPException(status_code=400, detail="WorkOS is not configured")

    # Generate CSRF state if not provided
    state = state or secrets.token_urlsafe(16)
    # Determine frontend base for final redirect. Browsers often omit Origin for
    # top-level GET navigations, so use Referer origin as a fallback.
    origin = fb or request.headers.get("origin")
    if not origin:
        referer = request.headers.get("referer")
        if referer:
            parsed = urlparse(referer)
            if parsed.scheme and parsed.netloc:
                origin = f"{parsed.scheme}://{parsed.netloc}"
    origin = origin or settings.FRONTEND_BASE_URL
    # Encode state payload with frontend base
    payload = {"state": state, "fb": origin}
    enc_state = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    # Determine provider (default to GoogleOAuth in non-production if unset)
    effective_provider = provider or settings.WORKOS_PROVIDER
    if not effective_provider and settings.ENVIRONMENT != "production":
        effective_provider = "GoogleOAuth"
    if not effective_provider or effective_provider not in ALLOWED_OAUTH_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid or missing provider. Use one of: "
                + ", ".join(sorted(ALLOWED_OAUTH_PROVIDERS))
                + "; or set WORKOS_PROVIDER in server config."
            ),
        )

    # Build AuthKit authorize URL manually
    from urllib.parse import urlencode
    params = {
        "client_id": settings.WORKOS_CLIENT_ID,
        "redirect_uri": settings.WORKOS_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "provider": effective_provider,
        "state": enc_state,
    }
    auth_url = f"https://api.workos.com/user_management/authorize?{urlencode(params)}"
    logger.info(
        "WorkOS login redirect",
        extra={
            "provider": effective_provider,
            "environment": settings.ENVIRONMENT,
            "redirect_uri": settings.WORKOS_REDIRECT_URI,
            "auth_url": auth_url,
        },
    )
    return RedirectResponse(url=auth_url, status_code=302)


# =========================
# WorkOS SSO (SAML/OIDC) Endpoints
# =========================

@router.get("/sso/login")
async def workos_sso_login(
    connection_id: Optional[str] = Query(None, description="WorkOS Connection ID (SAML/OIDC)"),
    organization_id: Optional[str] = Query(None, description="WorkOS Organization ID"),
    domain: Optional[str] = Query(None, description="Email domain to select a Connection"),
    state: Optional[str] = Query(None),
):
    if not is_workos_sso_configured():
        raise HTTPException(status_code=400, detail="WorkOS SSO is not configured")
    state = state or secrets.token_urlsafe(16)
    # Resolve selector: prefer explicit connection_id, else org, else domain, else settings
    resolved_connection_id = connection_id or settings.WORKOS_SSO_CONNECTION_ID
    if not any([resolved_connection_id, organization_id, domain]):
        raise HTTPException(
            status_code=400,
            detail=(
                "Missing SSO selector. Provide one of: connection_id, organization_id, or domain; "
                "or set WORKOS_SSO_CONNECTION_ID in server config."
            ),
        )
    # Build SSO authorize URL manually
    from urllib.parse import urlencode
    sso_params = {
        "client_id": settings.WORKOS_CLIENT_ID,
        "redirect_uri": settings.WORKOS_SSO_REDIRECT_URI,
        "response_type": "code",
        "state": state,
    }
    if resolved_connection_id:
        sso_params["connection_id"] = resolved_connection_id
    if organization_id:
        sso_params["organization_id"] = organization_id
    if domain:
        sso_params["domain"] = domain
    auth_url = f"https://api.workos.com/sso/authorize?{urlencode(sso_params)}"
    logger.info(
        "WorkOS SSO login redirect",
        extra={
            "connection_id": resolved_connection_id,
            "organization_id": organization_id,
            "domain": domain,
            "redirect_uri": settings.WORKOS_SSO_REDIRECT_URI,
            "auth_url": auth_url,
        },
    )
    return RedirectResponse(url=auth_url, status_code=302)


@router.get("/workos/debug")
async def workos_debug():
    """Quick configuration debug for WorkOS endpoints (no secrets)."""
    return {
        "user_management": {
            "configured": is_workos_configured(),
            "client_id": bool(settings.WORKOS_CLIENT_ID),
            "redirect_uri": settings.WORKOS_REDIRECT_URI,
            "provider_default": settings.WORKOS_PROVIDER,
            "allowed_providers": sorted(ALLOWED_OAUTH_PROVIDERS),
        },
        "sso": {
            "configured": is_workos_sso_configured(),
            "redirect_uri": settings.WORKOS_SSO_REDIRECT_URI,
            "default_connection_id": settings.WORKOS_SSO_CONNECTION_ID,
            "requires_selector": True,
        },
    }


@router.get("/sso/callback")
async def workos_sso_callback(
    code: str = Query(...),
    state: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if not is_workos_sso_configured():
        raise HTTPException(status_code=400, detail="WorkOS SSO is not configured")

    try:
        # Exchange authorization code for SSO profile (prefer v4 module API; fallback to client instance), with simple retries
        last_err = None
        for attempt in range(3):
            try:
                if hasattr(workos, 'sso') and hasattr(workos.sso, 'get_profile_and_token'):
                    sso_resp = workos.sso.get_profile_and_token(code=code)
                    break
                elif hasattr(workos, 'client') and hasattr(workos.client, 'sso') and hasattr(workos.client.sso, 'get_profile_and_token'):
                    sso_resp = workos.client.sso.get_profile_and_token(code=code)
                    break
                else:
                    raise HTTPException(status_code=500, detail="WorkOS SSO API not available")
            except Exception as e:
                last_err = e
                if attempt < 2:
                    import asyncio as _asyncio
                    await _asyncio.sleep(0.5 * (attempt + 1))
                else:
                    raise last_err

        profile = (sso_resp or {}).get("profile") or {}
        email = profile.get("email")
        first_name = profile.get("first_name") or ""
        last_name = profile.get("last_name") or ""
        if not email:
            raise HTTPException(status_code=400, detail="Missing email from SSO profile")

        # Find or create local user
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user:
            random_pw = secrets.token_urlsafe(24)
            hashed_password = get_password_hash(random_pw)
            from app.models.user import UserRole
            user = User(
                email=email,
                hashed_password=hashed_password,
                role=UserRole.CUSTOMER.value,
                first_name=first_name,
                last_name=last_name,
                is_verified=True,
            )
            db.add(user)
            await db.flush()
            prefs = UserPreferences(
                user_id=user.id,
                preferred_currency="KES",
                preferred_language="EN",
                display_format="standard",
            )
            db.add(prefs)
            await db.commit()
            await db.refresh(user)

        # Issue tokens
        access_token = create_access_token(data={"sub": str(user.id)})
        refresh_token = create_refresh_token(data={"sub": str(user.id)})

        redirect_to = f"{settings.FRONTEND_BASE_URL}/auth/callback#access_token={access_token}&refresh_token={refresh_token}"
        return RedirectResponse(url=redirect_to, status_code=302)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"WorkOS SSO callback error: {e}")
        raise HTTPException(status_code=500, detail="WorkOS SSO authentication failed")


@router.get("/workos/callback")
async def workos_callback(
    code: str = Query(...),
    state: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Handle WorkOS OAuth callback, create/find local user, and redirect to frontend with tokens"""
    if not is_workos_configured():
        raise HTTPException(status_code=400, detail="WorkOS is not configured")

    try:
        # Exchange authorization code for authenticated user (prefer v4 module API; fallback to client instance), with simple retries
        last_err = None
        for attempt in range(3):
            try:
                if hasattr(workos, 'user_management') and hasattr(workos.user_management, 'authenticate_with_code'):
                    auth_resp = workos.user_management.authenticate_with_code(
                        code=code,
                        client_id=settings.WORKOS_CLIENT_ID,
                        redirect_uri=settings.WORKOS_REDIRECT_URI,
                    )
                    break
                elif hasattr(workos, 'client') and hasattr(workos.client, 'user_management') and hasattr(workos.client.user_management, 'authenticate_with_code'):
                    # Client instance API: accepts only code in some versions
                    auth_resp = workos.client.user_management.authenticate_with_code(code=code)
                    break
                else:
                    raise HTTPException(status_code=500, detail="WorkOS User Management API not available")
            except Exception as e:
                last_err = e
                if attempt < 2:
                    import asyncio as _asyncio
                    await _asyncio.sleep(0.5 * (attempt + 1))
                else:
                    raise last_err
        logger.info("WorkOS UM: authenticate_with_code success", extra={"has_user": bool((auth_resp or {}).get("user"))})

        # Extract user profile
        w_user = (auth_resp or {}).get("user") or {}
        email = w_user.get("email")
        first_name = w_user.get("first_name") or ""
        last_name = w_user.get("last_name") or ""
        if not email:
            raise HTTPException(status_code=400, detail="Missing email from WorkOS profile")

        # Find or create local user
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            # Create a local user with a random password (not used for login)
            random_pw = secrets.token_urlsafe(24)
            hashed_password = get_password_hash(random_pw)
            from app.models.user import UserRole
            user = User(
                email=email,
                hashed_password=hashed_password,
                role=UserRole.CUSTOMER.value,
                first_name=first_name,
                last_name=last_name,
                is_verified=True,
            )
            db.add(user)
            await db.flush()

            # Create default preferences
            user_preferences = UserPreferences(
                user_id=user.id,
                preferred_currency="KES",
                preferred_language="EN",
                display_format="standard",
            )
            db.add(user_preferences)
            await db.commit()
            await db.refresh(user)

        # Issue tokens
        access_token = create_access_token(data={"sub": str(user.id)})
        refresh_token = create_refresh_token(data={"sub": str(user.id)})

        # Decode frontend base from state if provided
        frontend_base = settings.FRONTEND_BASE_URL
        try:
            if state:
                decoded = json.loads(base64.urlsafe_b64decode(state.encode()).decode())
                if isinstance(decoded, dict) and decoded.get('fb'):
                    frontend_base = decoded['fb']
        except Exception:
            pass
        # Redirect to frontend callback with tokens in hash fragment
        redirect_to = f"{frontend_base}/auth/callback#access_token={access_token}&refresh_token={refresh_token}"
        return RedirectResponse(url=redirect_to, status_code=302)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"WorkOS callback error: {e}")
        raise HTTPException(status_code=500, detail="WorkOS authentication failed")

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user"""
    try:
        # Check if user already exists
        result = await db.execute(select(User).where(User.email == user_data.email))
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create new user
        hashed_password = get_password_hash(user_data.password)
        new_user = User(
            email=user_data.email,
            hashed_password=hashed_password,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            phone=user_data.phone,
            role=user_data.role
        )
        
        db.add(new_user)
        await db.flush()  # Get the user ID
        
        # Create default user preferences
        user_preferences = UserPreferences(
            user_id=new_user.id,
            preferred_currency="KES",
            preferred_language="EN",
            display_format="standard"
        )
        
        db.add(user_preferences)
        await db.commit()
        hydrated_user = await _load_user_with_relations(db, new_user.id)
        if not hydrated_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to load registered user profile"
            )
        
        logger.info(f"New user registered: {hydrated_user.email}")
        return hydrated_user
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"User registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

@router.post("/login", response_model=UserLoginResponse)
async def login(user_credentials: UserLogin, db: AsyncSession = Depends(get_db)):
    """User login"""
    try:
        # Find user by email
        result = await db.execute(
            select(User)
            .options(
                selectinload(User.preferences),
                selectinload(User.addresses),
            )
            .where(User.email == user_credentials.email)
        )
        user = result.scalar_one_or_none()
        
        if not user or not verify_password(user_credentials.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user"
            )
        
        # Create tokens
        access_token = create_access_token(data={"sub": str(user.id)})
        refresh_token = create_refresh_token(data={"sub": str(user.id)})
        
        logger.info(f"User logged in: {user.email}")
        
        return UserLoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=user
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

@router.post("/refresh", response_model=TokenRefreshResponse)
async def refresh_token(token_data: TokenRefresh):
    """Refresh access token"""
    try:
        payload = jwt.decode(token_data.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Create new access token
        access_token = create_access_token(data={"sub": user_id})
        
        return TokenRefreshResponse(access_token=access_token)
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current user information (with preferences and addresses eagerly loaded)."""
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.preferences),
            selectinload(User.addresses),
        )
        .where(User.id == current_user.id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user
