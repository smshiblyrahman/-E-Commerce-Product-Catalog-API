# app/schemas/order.py
from decimal import Decimal
from datetime import datetime
from typing import List, Optional
from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema, TimestampSchema, PaginatedResponse
from app.models.order import OrderStatus, PaymentStatus, PaymentMethod


class AddressSchema(BaseSchema):
    """Address schema for orders."""
    
    street_address: str = Field(..., max_length=255)
    apartment: Optional[str] = Field(None, max_length=100)
    city: str = Field(..., max_length=100)
    state: str = Field(..., max_length=100)
    postal_code: str = Field(..., max_length=20)
    country: str = Field(default="USA", max_length=100)


class OrderItemResponse(BaseSchema):
    """Schema for order item response."""
    
    id: int
    product_id: Optional[int]
    product_name: str
    product_sku: str
    product_image: Optional[str]
    variant_name: Optional[str]
    unit_price: Decimal
    quantity: int
    discount_amount: Decimal
    total_price: Decimal
    options: Optional[dict]


class OrderCreate(BaseSchema):
    """Schema for creating an order."""
    
    shipping_address: AddressSchema
    billing_address: Optional[AddressSchema] = None
    
    payment_method: PaymentMethod
    shipping_method: Optional[str] = None
    
    customer_email: EmailStr
    customer_phone: Optional[str] = Field(None, max_length=20)
    customer_notes: Optional[str] = None
    
    coupon_code: Optional[str] = None
    
    # Optional: use saved address
    shipping_address_id: Optional[int] = None
    billing_address_id: Optional[int] = None


class OrderUpdate(BaseSchema):
    """Schema for updating an order."""
    
    status: Optional[OrderStatus] = None
    tracking_number: Optional[str] = None
    internal_notes: Optional[str] = None
    
    shipping_address: Optional[AddressSchema] = None
    billing_address: Optional[AddressSchema] = None


class OrderResponse(TimestampSchema):
    """Schema for order response."""
    
    id: int
    order_number: str
    status: OrderStatus
    
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    total: Decimal
    
    coupon_code: Optional[str]
    
    payment_status: PaymentStatus
    payment_method: Optional[PaymentMethod]
    paid_at: Optional[datetime]
    
    shipping_address: dict
    billing_address: Optional[dict]
    shipping_method: Optional[str]
    tracking_number: Optional[str]
    shipped_at: Optional[datetime]
    delivered_at: Optional[datetime]
    estimated_delivery: Optional[datetime]
    
    customer_email: str
    customer_phone: Optional[str]
    customer_notes: Optional[str]
    
    items: List[OrderItemResponse]
    item_count: int


class OrderListResponse(BaseSchema):
    """Simplified order response for lists."""
    
    id: int
    order_number: str
    status: OrderStatus
    payment_status: PaymentStatus
    total: Decimal
    item_count: int
    created_at: datetime


class OrderStatusUpdate(BaseSchema):
    """Schema for updating order status."""
    
    status: OrderStatus
    notes: Optional[str] = None
    tracking_number: Optional[str] = None


class OrderStatusHistoryResponse(BaseSchema):
    """Schema for order status history."""
    
    id: int
    status: OrderStatus
    previous_status: Optional[OrderStatus]
    notes: Optional[str]
    created_at: datetime


# Type alias for paginated orders
PaginatedOrders = PaginatedResponse[OrderListResponse]
