# app/services/cart_service.py
from decimal import Decimal
from typing import Optional
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import Cart, CartItem
from app.models.product import Product, ProductVariant, ProductStatus
from app.schemas.cart import CartItemCreate, CartItemUpdate
from app.cache.cache_manager import cache_manager
from app.core.exceptions import NotFoundError, ValidationError


class CartService:
    """Service for shopping cart operations."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.cache = cache_manager
    
    async def get_or_create_cart(
        self,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Get existing cart or create new one."""
        cart = await self._get_cart(user_id, session_id)
        
        if not cart:
            cart = Cart(user_id=user_id, session_id=session_id)
            self.db.add(cart)
            await self.db.commit()
            await self.db.refresh(cart)
        
        return cart
    
    async def get_cart(
        self,
        user_id: int = None,
        session_id: str = None,
        use_cache: bool = True
    ) -> Optional[Cart]:
        """Get cart with items."""
        # Try cache first
        if use_cache:
            cached = await self.cache.get_cart(user_id, session_id)
            if cached:
                # Reconstruct from cache
                pass
        
        cart = await self._get_cart(user_id, session_id)
        
        # Validate items and update cache
        if cart:
            await self._validate_cart_items(cart)
            if use_cache:
                await self.cache.set_cart(
                    cart.to_dict(),
                    user_id=user_id,
                    session_id=session_id
                )
        
        return cart
    
    async def _get_cart(
        self,
        user_id: int = None,
        session_id: str = None
    ) -> Optional[Cart]:
        """Internal method to get cart from database."""
        if not user_id and not session_id:
            return None
        
        conditions = []
        if user_id:
            conditions.append(Cart.user_id == user_id)
        if session_id:
            conditions.append(Cart.session_id == session_id)
        
        result = await self.db.execute(
            select(Cart)
            .options(
                selectinload(Cart.items).selectinload(CartItem.product),
                selectinload(Cart.items).selectinload(CartItem.variant)
            )
            .where(or_(*conditions) if len(conditions) > 1 else conditions[0])
        )
        return result.scalar_one_or_none()
    
    async def add_item(
        self,
        item_data: CartItemCreate,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Add item to cart."""
        # Get or create cart
        cart = await self.get_or_create_cart(user_id, session_id)
        
        # Validate product
        product = await self._validate_product(
            item_data.product_id,
            item_data.variant_id
        )
        
        # Check if item already exists
        existing_item = next(
            (
                item for item in cart.items
                if item.product_id == item_data.product_id
                and item.variant_id == item_data.variant_id
            ),
            None
        )
        
        if existing_item:
            # Update quantity
            new_quantity = existing_item.quantity + item_data.quantity
            await self._validate_quantity(product, new_quantity, item_data.variant_id)
            existing_item.quantity = new_quantity
        else:
            # Add new item
            await self._validate_quantity(product, item_data.quantity, item_data.variant_id)
            
            # Determine price
            unit_price = product.price
            if item_data.variant_id:
                variant = await self.db.get(ProductVariant, item_data.variant_id)
                if variant:
                    unit_price = variant.final_price
            
            cart_item = CartItem(
                cart_id=cart.id,
                product_id=item_data.product_id,
                variant_id=item_data.variant_id,
                quantity=item_data.quantity,
                unit_price=unit_price,
                options=item_data.options
            )
            self.db.add(cart_item)
        
        await self.db.commit()
        await self.db.refresh(cart)
        
        # Invalidate cache
        await self.cache.invalidate_cart(user_id, session_id)
        
        return cart
    
    async def update_item(
        self,
        item_id: int,
        update_data: CartItemUpdate,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Update cart item quantity."""
        cart = await self.get_cart(user_id, session_id, use_cache=False)
        if not cart:
            raise NotFoundError("Cart not found")
        
        # Find item
        item = next((i for i in cart.items if i.id == item_id), None)
        if not item:
            raise NotFoundError(f"Cart item with ID {item_id} not found")
        
        # Validate new quantity
        product = await self._validate_product(item.product_id, item.variant_id)
        await self._validate_quantity(product, update_data.quantity, item.variant_id)
        
        item.quantity = update_data.quantity
        
        await self.db.commit()
        await self.db.refresh(cart)
        await self.cache.invalidate_cart(user_id, session_id)
        
        return cart
    
    async def remove_item(
        self,
        item_id: int,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Remove item from cart."""
        cart = await self.get_cart(user_id, session_id, use_cache=False)
        if not cart:
            raise NotFoundError("Cart not found")
        
        # Find and remove item
        item = next((i for i in cart.items if i.id == item_id), None)
        if not item:
            raise NotFoundError(f"Cart item with ID {item_id} not found")
        
        await self.db.delete(item)
        await self.db.commit()
        await self.db.refresh(cart)
        await self.cache.invalidate_cart(user_id, session_id)
        
        return cart
    
    async def clear_cart(
        self,
        user_id: int = None,
        session_id: str = None
    ) -> bool:
        """Clear all items from cart."""
        cart = await self.get_cart(user_id, session_id, use_cache=False)
        if not cart:
            return True
        
        # Delete all items
        for item in cart.items:
            await self.db.delete(item)
        
        # Reset discounts
        cart.coupon_code = None
        cart.discount_amount = Decimal("0.00")
        
        await self.db.commit()
        await self.cache.invalidate_cart(user_id, session_id)
        
        return True
    
    async def apply_coupon(
        self,
        coupon_code: str,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Apply coupon code to cart."""
        cart = await self.get_cart(user_id, session_id, use_cache=False)
        if not cart:
            raise NotFoundError("Cart not found")
        
        # TODO: Implement coupon validation logic
        # For now, simple example with fixed discount
        discount = await self._validate_coupon(coupon_code, cart)
        
        cart.coupon_code = coupon_code
        cart.discount_amount = discount
        
        await self.db.commit()
        await self.db.refresh(cart)
        await self.cache.invalidate_cart(user_id, session_id)
        
        return cart
    
    async def remove_coupon(
        self,
        user_id: int = None,
        session_id: str = None
    ) -> Cart:
        """Remove coupon from cart."""
        cart = await self.get_cart(user_id, session_id, use_cache=False)
        if not cart:
            raise NotFoundError("Cart not found")
        
        cart.coupon_code = None
        cart.discount_amount = Decimal("0.00")
        
        await self.db.commit()
        await self.db.refresh(cart)
        await self.cache.invalidate_cart(user_id, session_id)
        
        return cart
    
    async def merge_carts(
        self,
        user_id: int,
        session_id: str
    ) -> Cart:
        """Merge guest cart into user cart after login."""
        user_cart = await self._get_cart(user_id=user_id)
        guest_cart = await self._get_cart(session_id=session_id)
        
        if not guest_cart:
            if user_cart:
                return user_cart
            return await self.get_or_create_cart(user_id=user_id)
        
        if not user_cart:
            # Assign guest cart to user
            guest_cart.user_id = user_id
            guest_cart.session_id = None
            await self.db.commit()
            await self.db.refresh(guest_cart)
            await self.cache.invalidate_cart(session_id=session_id)
            return guest_cart
        
        # Merge items from guest cart to user cart
        for guest_item in guest_cart.items:
            existing = next(
                (
                    i for i in user_cart.items
                    if i.product_id == guest_item.product_id
                    and i.variant_id == guest_item.variant_id
                ),
                None
            )
            
            if existing:
                # Update quantity
                existing.quantity += guest_item.quantity
            else:
                # Move item to user cart
                guest_item.cart_id = user_cart.id
        
        # Delete guest cart
        await self.db.delete(guest_cart)
        await self.db.commit()
        await self.db.refresh(user_cart)
        
        await self.cache.invalidate_cart(user_id=user_id)
        await self.cache.invalidate_cart(session_id=session_id)
        
        return user_cart
    
    async def _validate_product(
        self,
        product_id: int,
        variant_id: int = None
    ) -> Product:
        """Validate product is available for purchase."""
        result = await self.db.execute(
            select(Product)
            .options(selectinload(Product.variants))
            .where(
                and_(
                    Product.id == product_id,
                    Product.is_deleted == False,
                    Product.status == ProductStatus.ACTIVE
                )
            )
        )
        product = result.scalar_one_or_none()
        
        if not product:
            raise NotFoundError(f"Product with ID {product_id} not found or unavailable")
        
        if variant_id:
            variant = next((v for v in product.variants if v.id == variant_id), None)
            if not variant or not variant.is_active:
                raise NotFoundError(f"Product variant with ID {variant_id} not found")
        
        return product
    
    async def _validate_quantity(
        self,
        product: Product,
        quantity: int,
        variant_id: int = None
    ) -> None:
        """Validate requested quantity is available."""
        if not product.track_inventory:
            return
        
        if variant_id:
            variant = next((v for v in product.variants if v.id == variant_id), None)
            available = variant.quantity if variant else 0
        else:
            available = product.available_quantity
        
        if quantity > available and not product.allow_backorder:
            raise ValidationError(
                f"Requested quantity ({quantity}) exceeds available stock ({available})"
            )
    
    async def _validate_cart_items(self, cart: Cart) -> None:
        """Validate all cart items are still available and update prices."""
        items_to_remove = []
        
        for item in cart.items:
            try:
                product = await self._validate_product(item.product_id, item.variant_id)
                
                # Update price if changed
                current_price = product.price
                if item.variant_id:
                    variant = next(
                        (v for v in product.variants if v.id == item.variant_id),
                        None
                    )
                    if variant:
                        current_price = variant.final_price
                
                if item.unit_price != current_price:
                    item.unit_price = current_price
                
            except (NotFoundError, ValidationError):
                items_to_remove.append(item)
        
        # Remove unavailable items
        for item in items_to_remove:
            cart.items.remove(item)
            await self.db.delete(item)
        
        if items_to_remove:
            await self.db.commit()
    
    async def _validate_coupon(self, code: str, cart: Cart) -> Decimal:
        """Validate and calculate coupon discount."""
        # TODO: Implement proper coupon system
        # Example fixed discounts
        coupons = {
            "SAVE10": Decimal("10.00"),
            "SAVE20": Decimal("20.00"),
            "PERCENT10": cart.subtotal * Decimal("0.10"),
        }
        
        if code.upper() not in coupons:
            raise ValidationError(f"Invalid coupon code: {code}")
        
        return min(coupons[code.upper()], cart.subtotal)


def get_cart_service(db: AsyncSession) -> CartService:
    """Factory function for CartService."""
    return CartService(db)
