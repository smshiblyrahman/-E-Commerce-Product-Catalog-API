# app/schemas/category.py
from typing import List, Optional
from pydantic import Field

from app.schemas.base import BaseSchema, TimestampSchema


class CategoryBase(BaseSchema):
    """Base category schema."""
    
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    image_url: Optional[str] = Field(None, max_length=500)
    is_active: bool = True
    display_order: int = 0
    meta_title: Optional[str] = Field(None, max_length=200)
    meta_description: Optional[str] = Field(None, max_length=500)


class CategoryCreate(CategoryBase):
    """Schema for creating a category."""
    
    slug: Optional[str] = None
    parent_id: Optional[int] = None


class CategoryUpdate(BaseSchema):
    """Schema for updating a category."""
    
    name: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None
    display_order: Optional[int] = None
    parent_id: Optional[int] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None


class CategoryResponse(CategoryBase, TimestampSchema):
    """Schema for category response."""
    
    id: int
    slug: str
    parent_id: Optional[int] = None
    full_path: str


class CategoryTreeResponse(CategoryResponse):
    """Schema for category tree with nested children."""
    
    children: List["CategoryTreeResponse"] = []


CategoryTreeResponse.model_rebuild()
