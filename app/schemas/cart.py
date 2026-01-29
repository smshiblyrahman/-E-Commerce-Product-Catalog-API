# app/schemas/cart.py
from decimal import Decimal
from typing import List, Optional
from pydantic import Field

from app.schemas.base import BaseSchema, TimestampSchema


class CartItemBase(BaseSchema):
    """Base cart item schema."""
    
    product_id: int
    variant_id: Optional[int] = None
    quantity: int = Field(default=1, gt=0, le=100)
    options: Optional[dict] = None


class CartItemCreate(CartItemBase):
    """Schema for adding item to cart."""
    pass


class CartItemUpdate(BaseSchema):
    """Schema for updating cart item."""
    
    quantity: int = Field(..., gt=0, le=100)


class CartItemResponse(CartItemBase, TimestampSchema):
    """Schema for cart item response."""
    
    id: int
    unit_price: Decimal
    total_price: Decimal
    
    # Product details
    product_name: str
    product_slug: str
    product_image: Optional[str] = None
    product_sku: str
    variant_name: Optional[str] = None
    
    is_available: bool


class CartResponse(TimestampSchema):
    """Schema for cart response."""
    
    id: int
    items: List[CartItemResponse]
    coupon_code: Optional[str] = None
    discount_amount: Decimal
    subtotal: Decimal
    total: Decimal
    item_count: int
    
    # Estimated shipping (can be calculated based on rules)
    estimated_shipping: Optional[Decimal] = None
    estimated_tax: Optional[Decimal] = None
    estimated_total: Optional[Decimal] = None


class ApplyCouponRequest(BaseSchema):
    """Schema for applying coupon."""
    
    coupon_code: str = Field(..., min_length=1, max_length=50)


class CartSummary(BaseSchema):
    """Quick cart summary for header display."""
    
    item_count: int
    total: Decimal
