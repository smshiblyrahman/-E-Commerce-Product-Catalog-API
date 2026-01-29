# app/api/v1/endpoints/orders.py
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Cookie
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.order_service import OrderService, get_order_service
from app.schemas.order import (
    OrderCreate,
    OrderResponse,
    OrderListResponse,
    OrderStatusUpdate,
    OrderStatusHistoryResponse,
    PaginatedOrders
)
from app.schemas.base import MessageResponse, PaginatedResponse
from app.core.security import get_current_user, get_current_admin, get_current_user_optional
from app.models.user import User
from app.models.order import OrderStatus

router = APIRouter()


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    order_data: OrderCreate,
    session_id: Optional[str] = Cookie(None, alias="cart_session"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Create a new order from cart."""
    service = get_order_service(db)
    
    user_id = current_user.id if current_user else None
    order = await service.create_from_cart(
        order_data,
        user_id=user_id,
        session_id=session_id
    )
    
    return OrderResponse.model_validate(order)


@router.get("", response_model=PaginatedOrders)
async def list_orders(
    status: Optional[OrderStatus] = Query(None, description="Filter by status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List user's orders."""
    service = get_order_service(db)
    
    orders, total = await service.get_user_orders(
        current_user.id,
        status=status,
        page=page,
        page_size=page_size
    )
    
    total_pages = (total + page_size - 1) // page_size
    
    return PaginatedOrders(
        items=[OrderListResponse.model_validate(o) for o in orders],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1
    )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get order by ID."""
    service = get_order_service(db)
    order = await service.get_by_id(order_id, user_id=current_user.id)
    
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found"
        )
    
    return OrderResponse.model_validate(order)


@router.get("/number/{order_number}", response_model=OrderResponse)
async def get_order_by_number(
    order_number: str,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Get order by order number."""
    service = get_order_service(db)
    
    user_id = current_user.id if current_user else None
    order = await service.get_by_order_number(order_number, user_id=user_id)
    
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_number} not found"
        )
    
    return OrderResponse.model_validate(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    reason: Optional[str] = Query(None, description="Cancellation reason"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Cancel an order."""
    service = get_order_service(db)
    order = await service.cancel_order(
        order_id,
        user_id=current_user.id,
        reason=reason
    )
    return OrderResponse.model_validate(order)


@router.get("/{order_id}/history", response_model=list[OrderStatusHistoryResponse])
async def get_order_history(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get order status history."""
    service = get_order_service(db)
    order = await service.get_by_id(order_id, user_id=current_user.id)
    
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found"
        )
    
    return [OrderStatusHistoryResponse.model_validate(h) for h in order.status_history]


# Admin endpoints
@router.get("/admin/all", response_model=PaginatedOrders)
async def admin_list_orders(
    status: Optional[OrderStatus] = Query(None),
    user_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """List all orders (Admin only)."""
    service = get_order_service(db)
    orders, total = await service.get_all_orders(
        status=status,
        user_id=user_id,
        page=page,
        page_size=page_size
    )
    
    total_pages = (total + page_size - 1) // page_size
    
    return PaginatedOrders(
        items=[OrderListResponse.model_validate(o) for o in orders],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1
    )


@router.patch("/admin/{order_id}/status", response_model=OrderResponse)
async def admin_update_order_status(
    order_id: int,
    status_update: OrderStatusUpdate,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update order status (Admin only)."""
    service = get_order_service(db)
    order = await service.update_status(
        order_id,
        status_update,
        changed_by=current_user.id
    )
    return OrderResponse.model_validate(order)


@router.post("/admin/{order_id}/payment", response_model=OrderResponse)
async def admin_process_payment(
    order_id: int,
    transaction_id: str = Query(..., description="Payment transaction ID"),
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Process payment for order (Admin only)."""
    service = get_order_service(db)
    order = await service.process_payment(order_id, transaction_id)
    return OrderResponse.model_validate(order)
