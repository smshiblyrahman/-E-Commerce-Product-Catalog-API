# app/schemas/product.py
from decimal import Decimal
from typing import List, Optional
from pydantic import Field, field_validator
from slugify import slugify

from app.schemas.base import BaseSchema, TimestampSchema, PaginatedResponse
from app.models.product import ProductStatus


class ProductImageBase(BaseSchema):
    """Base product image schema."""
    
    url: str = Field(..., max_length=500)
    alt_text: Optional[str] = Field(None, max_length=200)
    is_primary: bool = False
    display_order: int = 0


class ProductImageCreate(ProductImageBase):
    """Schema for creating product image."""
    pass


class ProductImageResponse(ProductImageBase):
    """Schema for product image response."""
    
    id: int


class ProductVariantBase(BaseSchema):
    """Base product variant schema."""
    
    name: str = Field(..., max_length=100)
    sku: str = Field(..., max_length=100)
    price_adjustment: Decimal = Field(default=Decimal("0.00"))
    quantity: int = Field(default=0, ge=0)
    attributes: dict = Field(default_factory=dict)
    is_active: bool = True


class ProductVariantCreate(ProductVariantBase):
    """Schema for creating product variant."""
    pass


class ProductVariantResponse(ProductVariantBase):
    """Schema for product variant response."""
    
    id: int
    final_price: Decimal


class ProductBase(BaseSchema):
    """Base product schema."""
    
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    short_description: Optional[str] = Field(None, max_length=500)
    
    price: Decimal = Field(..., gt=0, decimal_places=2)
    compare_at_price: Optional[Decimal] = Field(None, decimal_places=2)
    cost_price: Optional[Decimal] = Field(None, decimal_places=2)
    
    category_id: Optional[int] = None
    brand: Optional[str] = Field(None, max_length=100)
    
    weight: Optional[Decimal] = None
    weight_unit: str = "kg"
    
    attributes: Optional[dict] = Field(default_factory=dict)
    tags: Optional[List[str]] = None
    
    meta_title: Optional[str] = Field(None, max_length=200)
    meta_description: Optional[str] = Field(None, max_length=500)


class ProductCreate(ProductBase):
    """Schema for creating a product."""
    
    sku: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = None
    quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=10, ge=0)
    track_inventory: bool = True
    allow_backorder: bool = False
    status: ProductStatus = ProductStatus.DRAFT
    is_featured: bool = False
    
    images: Optional[List[ProductImageCreate]] = None
    variants: Optional[List[ProductVariantCreate]] = None
    
    @field_validator("slug", mode="before")
    @classmethod
    def generate_slug(cls, v, info):
        if not v and "name" in info.data:
            return slugify(info.data["name"])
        return v


class ProductUpdate(BaseSchema):
    """Schema for updating a product."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = None
    description: Optional[str] = None
    short_description: Optional[str] = Field(None, max_length=500)
    
    price: Optional[Decimal] = Field(None, gt=0)
    compare_at_price: Optional[Decimal] = None
    cost_price: Optional[Decimal] = None
    
    category_id: Optional[int] = None
    brand: Optional[str] = None
    
    quantity: Optional[int] = Field(None, ge=0)
    low_stock_threshold: Optional[int] = Field(None, ge=0)
    track_inventory: Optional[bool] = None
    allow_backorder: Optional[bool] = None
    
    status: Optional[ProductStatus] = None
    is_featured: Optional[bool] = None
    is_new: Optional[bool] = None
    
    attributes: Optional[dict] = None
    tags: Optional[List[str]] = None
    
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None


class ProductResponse(ProductBase, TimestampSchema):
    """Schema for product response."""
    
    id: int
    slug: str
    sku: str
    quantity: int
    reserved_quantity: int
    low_stock_threshold: int
    track_inventory: bool
    allow_backorder: bool
    status: ProductStatus
    is_featured: bool
    is_new: bool
    
    images: List[ProductImageResponse] = []
    variants: List[ProductVariantResponse] = []
    
    # Computed fields
    available_quantity: int
    is_in_stock: bool
    discount_percentage: Optional[float] = None
    primary_image: Optional[str] = None
    average_rating: Optional[float] = None
    
    category_name: Optional[str] = None


class ProductListResponse(BaseSchema):
    """Simplified product response for lists."""
    
    id: int
    name: str
    slug: str
    sku: str
    price: Decimal
    compare_at_price: Optional[Decimal] = None
    primary_image: Optional[str] = None
    is_in_stock: bool
    is_featured: bool
    average_rating: Optional[float] = None
    discount_percentage: Optional[float] = None


class ProductSearchParams(BaseSchema):
    """Product search parameters."""
    
    query: Optional[str] = None
    category_id: Optional[int] = None
    brand: Optional[str] = None
    min_price: Optional[Decimal] = None
    max_price: Optional[Decimal] = None
    in_stock: Optional[bool] = None
    is_featured: Optional[bool] = None
    tags: Optional[List[str]] = None
    sort_by: str = Field(default="created_at", pattern="^(name|price|created_at|rating)$")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")


# Type alias for paginated products
PaginatedProducts = PaginatedResponse[ProductListResponse]
