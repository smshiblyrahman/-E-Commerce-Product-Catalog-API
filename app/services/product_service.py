# app/services/product_service.py
from decimal import Decimal
from typing import List, Optional, Tuple
from sqlalchemy import and_, or_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload
from slugify import slugify

from app.models.product import Product, ProductImage, ProductVariant, ProductStatus
from app.models.category import Category
from app.schemas.product import (
    ProductCreate, ProductUpdate, ProductSearchParams,
    ProductResponse, ProductListResponse
)
from app.cache.cache_manager import cache_manager, CacheManager
from app.core.exceptions import NotFoundError, ValidationError


class ProductService:
    """Service for product operations."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.cache = cache_manager
    
    async def create(self, product_data: ProductCreate) -> Product:
        """Create a new product."""
        # Generate unique slug
        slug = await self._generate_unique_slug(product_data.name, product_data.slug)
        
        # Validate SKU uniqueness
        existing = await self._get_by_sku(product_data.sku)
        if existing:
            raise ValidationError(f"Product with SKU '{product_data.sku}' already exists")
        
        # Validate category if provided
        if product_data.category_id:
            category = await self.db.get(Category, product_data.category_id)
            if not category:
                raise ValidationError(f"Category with ID {product_data.category_id} not found")
        
        # Create product
        product_dict = product_data.model_dump(exclude={"images", "variants"})
        product_dict["slug"] = slug
        
        product = Product(**product_dict)
        self.db.add(product)
        await self.db.flush()  # Get product ID
        
        # Add images
        if product_data.images:
            for idx, image_data in enumerate(product_data.images):
                image = ProductImage(
                    product_id=product.id,
                    **image_data.model_dump(),
                    display_order=idx
                )
                self.db.add(image)
        
        # Add variants
        if product_data.variants:
            for variant_data in product_data.variants:
                variant = ProductVariant(
                    product_id=product.id,
                    **variant_data.model_dump()
                )
                self.db.add(variant)
        
        await self.db.commit()
        await self.db.refresh(product)
        
        # Invalidate related caches
        await self.cache.invalidate_product(product.id, product.slug)
        
        return product
    
    async def get_by_id(self, product_id: int, use_cache: bool = True) -> Optional[Product]:
        """Get product by ID with caching."""
        # Try cache first
        if use_cache:
            cached = await self.cache.get_product(product_id)
            if cached:
                # Reconstruct Product from dict (simplified - in production use proper deserialization)
                result = await self.db.execute(
                    select(Product)
                    .options(
                        selectinload(Product.images),
                        selectinload(Product.variants),
                        selectinload(Product.category),
                        selectinload(Product.reviews)
                    )
                    .where(Product.id == product_id)
                )
                return result.scalar_one_or_none()
        
        # Query database
        result = await self.db.execute(
            select(Product)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.category),
                selectinload(Product.reviews)
            )
            .where(
                and_(
                    Product.id == product_id,
                    Product.is_deleted == False
                )
            )
        )
        product = result.scalar_one_or_none()
        
        # Cache result
        if product and use_cache:
            await self.cache.set_product(product_id, product.to_dict())
        
        return product
    
    async def get_by_slug(self, slug: str, use_cache: bool = True) -> Optional[Product]:
        """Get product by slug with caching."""
        if use_cache:
            cached = await self.cache.get_product_by_slug(slug)
            if cached:
                # Similar to get_by_id, reconstruct from cache
                pass
        
        result = await self.db.execute(
            select(Product)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.category),
                selectinload(Product.reviews)
            )
            .where(
                and_(
                    Product.slug == slug,
                    Product.is_deleted == False
                )
            )
        )
        product = result.scalar_one_or_none()
        
        if product and use_cache:
            await self.cache.set_product_by_slug(slug, product.to_dict())
        
        return product
    
    async def update(self, product_id: int, update_data: ProductUpdate) -> Product:
        """Update product."""
        product = await self.get_by_id(product_id, use_cache=False)
        if not product:
            raise NotFoundError(f"Product with ID {product_id} not found")
        
        old_slug = product.slug
        
        # Update fields
        update_dict = update_data.model_dump(exclude_unset=True)
        
        # Generate new slug if name changed
        if "name" in update_dict and not update_dict.get("slug"):
            update_dict["slug"] = await self._generate_unique_slug(
                update_dict["name"],
                exclude_id=product_id
            )
        
        for field, value in update_dict.items():
            setattr(product, field, value)
        
        await self.db.commit()
        await self.db.refresh(product)
        
        # Invalidate caches
        await self.cache.invalidate_product(product_id, old_slug)
        if product.slug != old_slug:
            await self.cache.invalidate_product(product_id, product.slug)
        
        return product
    
    async def delete(self, product_id: int, hard_delete: bool = False) -> bool:
        """Delete product (soft or hard delete)."""
        product = await self.get_by_id(product_id, use_cache=False)
        if not product:
            raise NotFoundError(f"Product with ID {product_id} not found")
        
        if hard_delete:
            await self.db.delete(product)
        else:
            product.is_deleted = True
            product.status = ProductStatus.INACTIVE
        
        await self.db.commit()
        await self.cache.invalidate_product(product_id, product.slug)
        
        return True
    
    async def search(
        self,
        params: ProductSearchParams,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[Product], int]:
        """Search products with filters and pagination."""
        # Generate cache key from params
        cache_key_hash = CacheManager.generate_hash(
            params.model_dump(),
            page=page,
            page_size=page_size
        )
        
        # Try cache
        cached = await self.cache.get_product_list(cache_key_hash)
        if cached:
            # In production, reconstruct products from cached data
            # For now, query database
            pass
        
        # Build query
        query = select(Product).where(Product.is_deleted == False)
        count_query = select(func.count(Product.id)).where(Product.is_deleted == False)
        
        # Apply filters
        filters = []
        
        if params.query:
            search_term = f"%{params.query}%"
            filters.append(
                or_(
                    Product.name.ilike(search_term),
                    Product.description.ilike(search_term),
                    Product.sku.ilike(search_term),
                    Product.brand.ilike(search_term)
                )
            )
        
        if params.category_id:
            filters.append(Product.category_id == params.category_id)
        
        if params.brand:
            filters.append(Product.brand.ilike(f"%{params.brand}%"))
        
        if params.min_price is not None:
            filters.append(Product.price >= params.min_price)
        
        if params.max_price is not None:
            filters.append(Product.price <= params.max_price)
        
        if params.in_stock:
            filters.append(
                or_(
                    Product.track_inventory == False,
                    Product.quantity > Product.reserved_quantity,
                    Product.allow_backorder == True
                )
            )
        
        if params.is_featured is not None:
            filters.append(Product.is_featured == params.is_featured)
        
        if params.tags:
            filters.append(Product.tags.overlap(params.tags))
        
        # Only active products for public search
        filters.append(Product.status == ProductStatus.ACTIVE)
        
        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))
        
        # Sorting
        sort_column = getattr(Product, params.sort_by, Product.created_at)
        if params.sort_order == "desc":
            query = query.order_by(sort_column.desc())
        else:
            query = query.order_by(sort_column.asc())
        
        # Pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        # Load relationships
        query = query.options(
            selectinload(Product.images),
            selectinload(Product.category)
        )
        
        # Execute queries
        result = await self.db.execute(query)
        products = result.scalars().all()
        
        count_result = await self.db.execute(count_query)
        total = count_result.scalar()
        
        # Cache results
        await self.cache.set_product_list(
            cache_key_hash,
            {"items": [p.to_dict() for p in products], "total": total}
        )
        
        return list(products), total
    
    async def get_featured(self, limit: int = 10) -> List[Product]:
        """Get featured products."""
        cached = await self.cache.get_featured_products()
        if cached:
            # Reconstruct from cache
            pass
        
        result = await self.db.execute(
            select(Product)
            .where(
                and_(
                    Product.is_deleted == False,
                    Product.status == ProductStatus.ACTIVE,
                    Product.is_featured == True
                )
            )
            .options(selectinload(Product.images))
            .order_by(Product.created_at.desc())
            .limit(limit)
        )
        products = result.scalars().all()
        
        await self.cache.set_featured_products([p.to_dict() for p in products])
        
        return list(products)
    
    async def get_by_category(
        self,
        category_id: int,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[Product], int]:
        """Get products by category."""
        params = ProductSearchParams(category_id=category_id)
        return await self.search(params, page, page_size)
    
    async def update_inventory(
        self,
        product_id: int,
        quantity_change: int,
        variant_id: int = None
    ) -> Product:
        """Update product inventory."""
        product = await self.get_by_id(product_id, use_cache=False)
        if not product:
            raise NotFoundError(f"Product with ID {product_id} not found")
        
        if variant_id:
            variant = next(
                (v for v in product.variants if v.id == variant_id),
                None
            )
            if not variant:
                raise NotFoundError(f"Variant with ID {variant_id} not found")
            
            new_quantity = variant.quantity + quantity_change
            if new_quantity < 0:
                raise ValidationError("Insufficient inventory")
            variant.quantity = new_quantity
        else:
            new_quantity = product.quantity + quantity_change
            if new_quantity < 0:
                raise ValidationError("Insufficient inventory")
            product.quantity = new_quantity
        
        # Update status based on inventory
        if product.track_inventory and product.quantity <= 0 and not product.allow_backorder:
            product.status = ProductStatus.OUT_OF_STOCK
        elif product.status == ProductStatus.OUT_OF_STOCK and product.quantity > 0:
            product.status = ProductStatus.ACTIVE
        
        await self.db.commit()
        await self.cache.invalidate_product(product_id, product.slug)
        
        return product
    
    async def reserve_inventory(
        self,
        product_id: int,
        quantity: int,
        variant_id: int = None
    ) -> bool:
        """Reserve inventory for an order."""
        product = await self.get_by_id(product_id, use_cache=False)
        if not product:
            raise NotFoundError(f"Product with ID {product_id} not found")
        
        available = product.available_quantity
        if variant_id:
            variant = next((v for v in product.variants if v.id == variant_id), None)
            if variant:
                available = variant.quantity
        
        if available < quantity and not product.allow_backorder:
            raise ValidationError(f"Insufficient inventory. Available: {available}")
        
        product.reserved_quantity += quantity
        await self.db.commit()
        await self.cache.invalidate_product(product_id, product.slug)
        
        return True
    
    async def release_inventory(
        self,
        product_id: int,
        quantity: int,
        variant_id: int = None
    ) -> bool:
        """Release reserved inventory."""
        product = await self.get_by_id(product_id, use_cache=False)
        if not product:
            return False
        
        product.reserved_quantity = max(0, product.reserved_quantity - quantity)
        await self.db.commit()
        await self.cache.invalidate_product(product_id, product.slug)
        
        return True
    
    async def _get_by_sku(self, sku: str) -> Optional[Product]:
        """Get product by SKU."""
        result = await self.db.execute(
            select(Product).where(Product.sku == sku)
        )
        return result.scalar_one_or_none()
    
    async def _generate_unique_slug(
        self,
        name: str,
        base_slug: str = None,
        exclude_id: int = None
    ) -> str:
        """Generate unique slug for product."""
        slug = base_slug or slugify(name)
        original_slug = slug
        counter = 1
        
        while True:
            query = select(Product.id).where(Product.slug == slug)
            if exclude_id:
                query = query.where(Product.id != exclude_id)
            
            result = await self.db.execute(query)
            if not result.scalar():
                return slug
            
            slug = f"{original_slug}-{counter}"
            counter += 1


def get_product_service(db: AsyncSession) -> ProductService:
    """Factory function for ProductService."""
    return ProductService(db)
