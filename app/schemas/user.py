"""
User-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from app.models.user import UserRole

# Base schemas
class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)

class UserPreferencesBase(BaseModel):
    """Base user preferences schema"""
    preferred_currency: str = Field("KES", max_length=3)
    preferred_language: str = Field("EN", max_length=2)
    display_format: str = Field("standard", max_length=50)
    theme_mode: str = Field("system", pattern=r"^(system|light|dark)$")
    primary_palette: str = Field("default", max_length=50)

class AddressBase(BaseModel):
    """Base address schema"""
    line1: str = Field(..., max_length=255)
    line2: Optional[str] = Field(None, max_length=255)
    city: str = Field(..., max_length=100)
    county: str = Field(..., max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: str = Field("Kenya", max_length=100)
    is_default: bool = False

# Create schemas
class UserCreate(UserBase):
    """User creation schema"""
    password: str = Field(..., min_length=8)
    role: UserRole = UserRole.CUSTOMER

class UserPreferencesCreate(UserPreferencesBase):
    """User preferences creation schema"""
    pass

class AddressCreate(AddressBase):
    """Address creation schema"""
    pass

# Update schemas
class UserUpdate(BaseModel):
    """User update schema"""
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None

class UserPreferencesUpdate(BaseModel):
    """User preferences update schema"""
    preferred_currency: Optional[str] = Field(None, max_length=3)
    preferred_language: Optional[str] = Field(None, max_length=2)
    display_format: Optional[str] = Field(None, max_length=50)
    theme_mode: Optional[str] = Field(None, pattern=r"^(system|light|dark)$")
    primary_palette: Optional[str] = Field(None, max_length=50)

class AddressUpdate(BaseModel):
    """Address update schema"""
    line1: Optional[str] = Field(None, max_length=255)
    line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    county: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=100)
    is_default: Optional[bool] = None

# Response schemas
class AddressResponse(AddressBase):
    """Address response schema"""
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class UserPreferencesResponse(UserPreferencesBase):
    """User preferences response schema"""
    id: int
    user_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class UserResponse(UserBase):
    """User response schema"""
    id: int
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    preferences: Optional[UserPreferencesResponse] = None
    addresses: List[AddressResponse] = []
    
    class Config:
        from_attributes = True

# Admin schemas
class UserAdminUpdate(BaseModel):
    """Admin user update schema"""
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None

# Authentication schemas
class UserLogin(BaseModel):
    """User login schema"""
    email: EmailStr
    password: str

class UserLoginResponse(BaseModel):
    """User login response schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

class TokenRefresh(BaseModel):
    """Token refresh schema"""
    refresh_token: str

class TokenRefreshResponse(BaseModel):
    """Token refresh response schema"""
    access_token: str
    token_type: str = "bearer"
