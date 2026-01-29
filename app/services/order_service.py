# app/services/order_service.py
from decimal import Decimal
from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy import select, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.order import Order, OrderItem, OrderStatus, OrderStatusHistory, PaymentStatus
from app.models.cart import Cart
from app.models.user import User
from app.schemas.order import OrderCreate, OrderUpdate, OrderStatusUpdate
from app.services.cart_service import CartService
from app.services.product_service import ProductService
from app.cache.cache_manager import cache_manager
from app.core.exceptions import NotFoundError, ValidationError


class OrderService:
    """Service for order operations."""
    
    TAX_RATE = Decimal("0.08")  # 8% tax
    FREE_SHIPPING_THRESHOLD = Decimal("100.00")
    STANDARD_SHIPPING = Decimal("9.99")
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.cache = cache_manager
        self.cart_service = CartService(db)
        self.product_service = ProductService(db)
    
    async def create_from_cart(
        self,
        order_data: OrderCreate,
        user_id: int = None,
        session_id: str = None
    ) -> Order:
        """Create order from shopping cart."""
        # Get cart
        cart = await self.cart_service.get_cart(user_id, session_id, use_cache=False)
        if not cart or not cart.items:
            raise ValidationError("Cart is empty")
        
        # Validate all items and reserve inventory
        for item in cart.items:
            await self.product_service.reserve_inventory(
                item.product_id,
                item.quantity,
                item.variant_id
            )
        
        # Calculate totals
        subtotal = cart.subtotal
        discount = cart.discount_amount
        tax = (subtotal - discount) * self.TAX_RATE
        shipping = self._calculate_shipping(subtotal - discount)
        total = subtotal - discount + tax + shipping
        
        # Create order
        order = Order(
            user_id=user_id,
            subtotal=subtotal,
            discount_amount=discount,
            tax_amount=tax,
            shipping_amount=shipping,
            total=total,
            coupon_code=cart.coupon_code,
            payment_method=order_data.payment_method,
            shipping_method=order_data.shipping_method,
            shipping_address=order_data.shipping_address.model_dump(),
            billing_address=(
                order_data.billing_address.model_dump()
                if order_data.billing_address
                else order_data.shipping_address.model_dump()
            ),
            customer_email=order_data.customer_email,
            customer_phone=order_data.customer_phone,
            customer_notes=order_data.customer_notes,
        )
        
        self.db.add(order)
        await self.db.flush()
        
        # Create order items
        for cart_item in cart.items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=cart_item.product_id,
                variant_id=cart_item.variant_id,
                product_name=cart_item.product.name,
                product_sku=cart_item.product.sku,
                product_image=cart_item.product.primary_image,
                variant_name=cart_item.variant.name if cart_item.variant else None,
                unit_price=cart_item.unit_price,
                quantity=cart_item.quantity,
                total_price=cart_item.total_price,
                options=cart_item.options,
            )
            self.db.add(order_item)
        
        # Add initial status history
        status_history = OrderStatusHistory(
            order_id=order.id,
            status=OrderStatus.PENDING,
            notes="Order created"
        )
        self.db.add(status_history)
        
        # Clear cart
        await self.cart_service.clear_cart(user_id, session_id)
        
        await self.db.commit()
        await self.db.refresh(order)
        
        return order
    
    async def get_by_id(self, order_id: int, user_id: int = None) -> Optional[Order]:
        """Get order by ID."""
        query = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.status_history)
            )
            .where(Order.id == order_id)
        )
        
        if user_id:
            query = query.where(Order.user_id == user_id)
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_by_order_number(
        self,
        order_number: str,
        user_id: int = None
    ) -> Optional[Order]:
        """Get order by order number."""
        query = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.status_history)
            )
            .where(Order.order_number == order_number)
        )
        
        if user_id:
            query = query.where(Order.user_id == user_id)
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_user_orders(
        self,
        user_id: int,
        status: OrderStatus = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[Order], int]:
        """Get orders for a user."""
        query = (
            select(Order)
            .where(Order.user_id == user_id)
            .options(selectinload(Order.items))
        )
        count_query = select(func.count(Order.id)).where(Order.user_id == user_id)
        
        if status:
            query = query.where(Order.status == status)
            count_query = count_query.where(Order.status == status)
        
        # Pagination
        offset = (page - 1) * page_size
        query = query.order_by(Order.created_at.desc()).offset(offset).limit(page_size)
        
        result = await self.db.execute(query)
        orders = result.scalars().all()
        
        count_result = await self.db.execute(count_query)
        total = count_result.scalar()
        
        return list(orders), total
    
    async def get_all_orders(
        self,
        status: OrderStatus = None,
        user_id: int = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[Order], int]:
        """Get all orders (admin)."""
        query = select(Order).options(selectinload(Order.items))
        count_query = select(func.count(Order.id))
        
        filters = []
        if status:
            filters.append(Order.status == status)
        if user_id:
            filters.append(Order.user_id == user_id)
        
        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))
        
        offset = (page - 1) * page_size
        query = query.order_by(Order.created_at.desc()).offset(offset).limit(page_size)
        
        result = await self.db.execute(query)
        orders = result.scalars().all()
        
        count_result = await self.db.execute(count_query)
        total = count_result.scalar()
        
        return list(orders), total
    
    async def update_status(
        self,
        order_id: int,
        status_update: OrderStatusUpdate,
        changed_by: int = None
    ) -> Order:
        """Update order status."""
        order = await self.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order with ID {order_id} not found")
        
        # Validate status transition
        self._validate_status_transition(order.status, status_update.status)
        
        previous_status = order.status
        order.status = status_update.status
        
        # Handle status-specific updates
        if status_update.status == OrderStatus.SHIPPED:
            order.shipped_at = datetime.utcnow()
            if status_update.tracking_number:
                order.tracking_number = status_update.tracking_number
        elif status_update.status == OrderStatus.DELIVERED:
            order.delivered_at = datetime.utcnow()
        elif status_update.status == OrderStatus.CANCELLED:
            # Release reserved inventory
            await self._release_order_inventory(order)
        
        # Add status history
        history = OrderStatusHistory(
            order_id=order.id,
            status=status_update.status,
            previous_status=previous_status,
            notes=status_update.notes,
            changed_by=changed_by
        )
        self.db.add(history)
        
        await self.db.commit()
        await self.db.refresh(order)
        
        return order
    
    async def process_payment(
        self,
        order_id: int,
        transaction_id: str
    ) -> Order:
        """Process payment for order."""
        order = await self.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order with ID {order_id} not found")
        
        if order.payment_status == PaymentStatus.COMPLETED:
            raise ValidationError("Order is already paid")
        
        # Update payment status
        order.payment_status = PaymentStatus.COMPLETED
        order.payment_transaction_id = transaction_id
        order.paid_at = datetime.utcnow()
        
        # Update order status
        if order.status == OrderStatus.PENDING:
            order.status = OrderStatus.CONFIRMED
            
            # Deduct inventory (actually reduce quantity)
            for item in order.items:
                await self.product_service.update_inventory(
                    item.product_id,
                    -item.quantity,
                    item.variant_id
                )
                # Release reservation
                await self.product_service.release_inventory(
                    item.product_id,
                    item.quantity,
                    item.variant_id
                )
        
        await self.db.commit()
        await self.db.refresh(order)
        
        return order
    
    async def cancel_order(
        self,
        order_id: int,
        user_id: int = None,
        reason: str = None
    ) -> Order:
        """Cancel an order."""
        order = await self.get_by_id(order_id, user_id)
        if not order:
            raise NotFoundError(f"Order with ID {order_id} not found")
        
        if not order.can_cancel:
            raise ValidationError(
                f"Order cannot be cancelled in status: {order.status}"
            )
        
        return await self.update_status(
            order_id,
            OrderStatusUpdate(
                status=OrderStatus.CANCELLED,
                notes=reason or "Cancelled by customer"
            )
        )
    
    async def _release_order_inventory(self, order: Order) -> None:
        """Release inventory for cancelled order."""
        for item in order.items:
            await self.product_service.release_inventory(
                item.product_id,
                item.quantity,
                item.variant_id
            )
    
    def _calculate_shipping(self, subtotal: Decimal) -> Decimal:
        """Calculate shipping cost."""
        if subtotal >= self.FREE_SHIPPING_THRESHOLD:
            return Decimal("0.00")
        return self.STANDARD_SHIPPING
    
    def _validate_status_transition(
        self,
        current: OrderStatus,
        new: OrderStatus
    ) -> None:
        """Validate order status transition."""
        valid_transitions = {
            OrderStatus.PENDING: [
                OrderStatus.CONFIRMED,
                OrderStatus.CANCELLED,
                OrderStatus.FAILED
            ],
            OrderStatus.CONFIRMED: [
                OrderStatus.PROCESSING,
                OrderStatus.CANCELLED
            ],
            OrderStatus.PROCESSING: [
                OrderStatus.SHIPPED,
                OrderStatus.CANCELLED
            ],
            OrderStatus.SHIPPED: [
                OrderStatus.DELIVERED
            ],
            OrderStatus.DELIVERED: [
                OrderStatus.REFUNDED
            ],
        }
        
        if new not in valid_transitions.get(current, []):
            raise ValidationError(
                f"Invalid status transition from {current} to {new}"
            )


def get_order_service(db: AsyncSession) -> OrderService:
    """Factory function for OrderService."""
    return OrderService(db)
