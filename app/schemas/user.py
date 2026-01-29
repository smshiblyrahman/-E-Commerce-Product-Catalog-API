# app/schemas/user.py
from typing import List, Optional
from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema, TimestampSchema
from app.models.user import UserRole


class UserBase(BaseSchema):
    """Base user schema."""
    
    email: EmailStr
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)


class UserCreate(UserBase):
    """Schema for creating a user."""
    
    password: str = Field(..., min_length=8)


class UserUpdate(BaseSchema):
    """Schema for updating a user."""
    
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None


class UserResponse(UserBase, TimestampSchema):
    """Schema for user response."""
    
    id: int
    is_active: bool
    is_verified: bool
    role: UserRole
    avatar_url: Optional[str] = None
    full_name: str


class AddressBase(BaseSchema):
    """Base address schema."""
    
    label: str = Field(default="Home", max_length=50)
    street_address: str = Field(..., max_length=255)
    apartment: Optional[str] = Field(None, max_length=100)
    city: str = Field(..., max_length=100)
    state: str = Field(..., max_length=100)
    postal_code: str = Field(..., max_length=20)
    country: str = Field(default="USA", max_length=100)
    is_default: bool = False


class AddressCreate(AddressBase):
    """Schema for creating an address."""
    pass


class AddressResponse(AddressBase, TimestampSchema):
    """Schema for address response."""
    
    id: int
    user_id: int
