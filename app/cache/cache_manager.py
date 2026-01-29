# app/cache/cache_manager.py
from functools import wraps
from typing import Any, Callable, Optional, Type
import hashlib
import json

from app.cache.redis_client import redis_client
from app.core.config import settings


class CacheKey:
    """Cache key generators."""
    
    # Product keys
    PRODUCT = "product:{id}"
    PRODUCT_BY_SLUG = "product:slug:{slug}"
    PRODUCT_LIST = "products:list:{hash}"
    PRODUCT_FEATURED = "products:featured"
    PRODUCT_CATEGORY = "products:category:{category_id}"
    
    # Category keys
    CATEGORY = "category:{id}"
    CATEGORY_BY_SLUG = "category:slug:{slug}"
    CATEGORY_LIST = "categories:list"
    CATEGORY_TREE = "categories:tree"
    
    # Cart keys
    CART_USER = "cart:user:{user_id}"
    CART_SESSION = "cart:session:{session_id}"
    
    # User keys
    USER = "user:{id}"
    USER_ORDERS = "user:{user_id}:orders"
    
    # Search keys
    SEARCH_PRODUCTS = "search:products:{hash}"


class CacheManager:
    """Cache management utilities."""
    
    def __init__(self):
        self.client = redis_client
        self.default_ttl = settings.REDIS_CACHE_EXPIRE
    
    @staticmethod
    def generate_hash(*args, **kwargs) -> str:
        """Generate hash from arguments for cache keys."""
        key_data = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True, default=str)
        return hashlib.md5(key_data.encode()).hexdigest()[:12]
    
    # Product cache methods
    async def get_product(self, product_id: int) -> Optional[dict]:
        """Get cached product."""
        key = CacheKey.PRODUCT.format(id=product_id)
        return await self.client.get(key)
    
    async def set_product(self, product_id: int, data: dict, ttl: int = None) -> bool:
        """Cache product data."""
        key = CacheKey.PRODUCT.format(id=product_id)
        return await self.client.set(key, data, ttl or self.default_ttl)
    
    async def invalidate_product(self, product_id: int, slug: str = None) -> None:
        """Invalidate product cache."""
        await self.client.delete(CacheKey.PRODUCT.format(id=product_id))
        
        if slug:
            await self.client.delete(CacheKey.PRODUCT_BY_SLUG.format(slug=slug))
        
        # Also invalidate list caches
        await self.client.delete_pattern("products:list:*")
        await self.client.delete(CacheKey.PRODUCT_FEATURED)
    
    async def get_product_by_slug(self, slug: str) -> Optional[dict]:
        """Get cached product by slug."""
        key = CacheKey.PRODUCT_BY_SLUG.format(slug=slug)
        return await self.client.get(key)
    
    async def set_product_by_slug(self, slug: str, data: dict, ttl: int = None) -> bool:
        """Cache product by slug."""
        key = CacheKey.PRODUCT_BY_SLUG.format(slug=slug)
        return await self.client.set(key, data, ttl or self.default_ttl)
    
    async def get_product_list(self, params_hash: str) -> Optional[dict]:
        """Get cached product list."""
        key = CacheKey.PRODUCT_LIST.format(hash=params_hash)
        return await self.client.get(key)
    
    async def set_product_list(self, params_hash: str, data: dict, ttl: int = 300) -> bool:
        """Cache product list (shorter TTL for lists)."""
        key = CacheKey.PRODUCT_LIST.format(hash=params_hash)
        return await self.client.set(key, data, ttl)
    
    async def get_featured_products(self) -> Optional[list]:
        """Get cached featured products."""
        return await self.client.get(CacheKey.PRODUCT_FEATURED)
    
    async def set_featured_products(self, data: list, ttl: int = 600) -> bool:
        """Cache featured products."""
        return await self.client.set(CacheKey.PRODUCT_FEATURED, data, ttl)
    
    # Category cache methods
    async def get_category(self, category_id: int) -> Optional[dict]:
        """Get cached category."""
        key = CacheKey.CATEGORY.format(id=category_id)
        return await self.client.get(key)
    
    async def set_category(self, category_id: int, data: dict, ttl: int = None) -> bool:
        """Cache category data."""
        key = CacheKey.CATEGORY.format(id=category_id)
        return await self.client.set(key, data, ttl or self.default_ttl)
    
    async def invalidate_category(self, category_id: int, slug: str = None) -> None:
        """Invalidate category cache."""
        await self.client.delete(CacheKey.CATEGORY.format(id=category_id))
        
        if slug:
            await self.client.delete(CacheKey.CATEGORY_BY_SLUG.format(slug=slug))
        
        await self.client.delete(CacheKey.CATEGORY_LIST)
        await self.client.delete(CacheKey.CATEGORY_TREE)
    
    async def get_category_tree(self) -> Optional[list]:
        """Get cached category tree."""
        return await self.client.get(CacheKey.CATEGORY_TREE)
    
    async def set_category_tree(self, data: list, ttl: int = 3600) -> bool:
        """Cache category tree."""
        return await self.client.set(CacheKey.CATEGORY_TREE, data, ttl)
    
    # Cart cache methods
    async def get_cart(self, user_id: int = None, session_id: str = None) -> Optional[dict]:
        """Get cached cart."""
        if user_id:
            key = CacheKey.CART_USER.format(user_id=user_id)
        elif session_id:
            key = CacheKey.CART_SESSION.format(session_id=session_id)
        else:
            return None
        
        return await self.client.get(key)
    
    async def set_cart(
        self,
        data: dict,
        user_id: int = None,
        session_id: str = None,
        ttl: int = 86400  # 24 hours
    ) -> bool:
        """Cache cart data."""
        if user_id:
            key = CacheKey.CART_USER.format(user_id=user_id)
        elif session_id:
            key = CacheKey.CART_SESSION.format(session_id=session_id)
        else:
            return False
        
        return await self.client.set(key, data, ttl)
    
    async def invalidate_cart(self, user_id: int = None, session_id: str = None) -> None:
        """Invalidate cart cache."""
        if user_id:
            await self.client.delete(CacheKey.CART_USER.format(user_id=user_id))
        if session_id:
            await self.client.delete(CacheKey.CART_SESSION.format(session_id=session_id))
    
    # Bulk invalidation
    async def invalidate_all_products(self) -> int:
        """Invalidate all product caches."""
        count = 0
        count += await self.client.delete_pattern("product:*")
        count += await self.client.delete_pattern("products:*")
        return count
    
    async def invalidate_all_categories(self) -> int:
        """Invalidate all category caches."""
        count = 0
        count += await self.client.delete_pattern("category:*")
        count += await self.client.delete_pattern("categories:*")
        return count


# Global cache manager instance
cache_manager = CacheManager()


def cached(
    key_template: str,
    ttl: int = None,
    key_builder: Callable = None
):
    """
    Decorator for caching function results.
    
    Usage:
        @cached("product:{product_id}", ttl=3600)
        async def get_product(product_id: int):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                # Simple substitution
                cache_key = key_template.format(**kwargs)
            
            # Try to get from cache
            cached_value = await redis_client.get(cache_key)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Cache result
            if result is not None:
                await redis_client.set(
                    cache_key,
                    result,
                    ttl or settings.REDIS_CACHE_EXPIRE
                )
            
            return result
        
        return wrapper
    return decorator
