# app/api/v1/endpoints/cart.py
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Cookie, Response
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.db.session import get_db
from app.services.cart_service import CartService, get_cart_service
from app.schemas.cart import (
    CartItemCreate,
    CartItemUpdate,
    CartResponse,
    CartSummary,
    ApplyCouponRequest
)
from app.schemas.base import MessageResponse
from app.core.security import get_current_user_optional, get_current_user
from app.models.user import User

router = APIRouter()


def get_session_id(
    session_id: Optional[str] = Cookie(None, alias="cart_session")
) -> Optional[str]:
    """Get session ID from cookie."""
    return session_id


@router.get("", response_model=CartResponse)
async def get_cart(
    response: Response,
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Get current shopping cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    
    # Generate session ID for guests
    if not user_id and not session_id:
        session_id = str(uuid.uuid4())
        response.set_cookie(
            key="cart_session",
            value=session_id,
            max_age=86400 * 30,  # 30 days
            httponly=True,
            samesite="lax"
        )
    
    cart = await service.get_cart(user_id=user_id, session_id=session_id)
    
    if not cart:
        cart = await service.get_or_create_cart(user_id=user_id, session_id=session_id)
    
    return CartResponse.model_validate(cart)


@router.get("/summary", response_model=CartSummary)
async def get_cart_summary(
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Get cart summary (for header display)."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    cart = await service.get_cart(user_id=user_id, session_id=session_id)
    
    if not cart:
        return CartSummary(item_count=0, total=0)
    
    return CartSummary(
        item_count=cart.item_count,
        total=cart.total
    )


@router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
async def add_to_cart(
    item: CartItemCreate,
    response: Response,
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Add item to cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    
    # Generate session ID for guests
    if not user_id and not session_id:
        session_id = str(uuid.uuid4())
        response.set_cookie(
            key="cart_session",
            value=session_id,
            max_age=86400 * 30,
            httponly=True,
            samesite="lax"
        )
    
    cart = await service.add_item(item, user_id=user_id, session_id=session_id)
    return CartResponse.model_validate(cart)


@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_cart_item(
    item_id: int,
    update: CartItemUpdate,
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Update cart item quantity."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    cart = await service.update_item(
        item_id,
        update,
        user_id=user_id,
        session_id=session_id
    )
    return CartResponse.model_validate(cart)


@router.delete("/items/{item_id}", response_model=CartResponse)
async def remove_cart_item(
    item_id: int,
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Remove item from cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    cart = await service.remove_item(item_id, user_id=user_id, session_id=session_id)
    return CartResponse.model_validate(cart)


@router.delete("", response_model=MessageResponse)
async def clear_cart(
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Clear all items from cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    await service.clear_cart(user_id=user_id, session_id=session_id)
    return MessageResponse(message="Cart cleared successfully")


@router.post("/coupon", response_model=CartResponse)
async def apply_coupon(
    coupon: ApplyCouponRequest,
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Apply coupon code to cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    cart = await service.apply_coupon(
        coupon.coupon_code,
        user_id=user_id,
        session_id=session_id
    )
    return CartResponse.model_validate(cart)


@router.delete("/coupon", response_model=CartResponse)
async def remove_coupon(
    session_id: Optional[str] = Depends(get_session_id),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """Remove coupon from cart."""
    service = get_cart_service(db)
    
    user_id = current_user.id if current_user else None
    cart = await service.remove_coupon(user_id=user_id, session_id=session_id)
    return CartResponse.model_validate(cart)


@router.post("/merge", response_model=CartResponse)
async def merge_carts(
    session_id: Optional[str] = Depends(get_session_id),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Merge guest cart with user cart after login."""
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No guest cart to merge"
        )
    
    service = get_cart_service(db)
    cart = await service.merge_carts(current_user.id, session_id)
    return CartResponse.model_validate(cart)
