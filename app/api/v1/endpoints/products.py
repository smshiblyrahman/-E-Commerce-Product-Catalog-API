# app/api/v1/endpoints/products.py
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, get_db_read_only
from app.services.product_service import ProductService, get_product_service
from app.schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    ProductSearchParams,
    PaginatedProducts
)
from app.schemas.base import MessageResponse, PaginatedResponse
from app.core.security import get_current_user, get_current_admin
from app.models.user import User
from app.core.config import settings

router = APIRouter()


@router.get("", response_model=PaginatedProducts)
async def list_products(
    query: Optional[str] = Query(None, description="Search query"),
    category_id: Optional[int] = Query(None, description="Filter by category"),
    brand: Optional[str] = Query(None, description="Filter by brand"),
    min_price: Optional[float] = Query(None, ge=0, description="Minimum price"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price"),
    in_stock: Optional[bool] = Query(None, description="Filter by stock availability"),
    is_featured: Optional[bool] = Query(None, description="Filter featured products"),
    sort_by: str = Query("created_at", regex="^(name|price|created_at|rating)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db_read_only)
):
    """List products with filtering, sorting, and pagination."""
    service = get_product_service(db)
    
    search_params = ProductSearchParams(
        query=query,
        category_id=category_id,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        is_featured=is_featured,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    products, total = await service.search(search_params, page, page_size)
    
    total_pages = (total + page_size - 1) // page_size
    
    return PaginatedProducts(
        items=[ProductListResponse.model_validate(p) for p in products],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1
    )


@router.get("/featured", response_model=List[ProductListResponse])
async def get_featured_products(
    limit: int = Query(10, ge=1, le=50, description="Number of products"),
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get featured products for homepage."""
    service = get_product_service(db)
    products = await service.get_featured(limit)
    return [ProductListResponse.model_validate(p) for p in products]


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get product by ID."""
    service = get_product_service(db)
    product = await service.get_by_id(product_id)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    return ProductResponse.model_validate(product)


@router.get("/slug/{slug}", response_model=ProductResponse)
async def get_product_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get product by slug."""
    service = get_product_service(db)
    product = await service.get_by_slug(slug)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with slug '{slug}' not found"
        )
    
    return ProductResponse.model_validate(product)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Create a new product (Admin only)."""
    service = get_product_service(db)
    product = await service.create(product_data)
    return ProductResponse.model_validate(product)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    update_data: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Update a product (Admin only)."""
    service = get_product_service(db)
    product = await service.update(product_id, update_data)
    return ProductResponse.model_validate(product)


@router.delete("/{product_id}", response_model=MessageResponse)
async def delete_product(
    product_id: int,
    hard_delete: bool = Query(False, description="Permanently delete"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Delete a product (Admin only)."""
    service = get_product_service(db)
    await service.delete(product_id, hard_delete)
    return MessageResponse(message=f"Product {product_id} deleted successfully")


@router.post("/{product_id}/inventory", response_model=ProductResponse)
async def update_inventory(
    product_id: int,
    quantity_change: int = Query(..., description="Quantity to add (negative to subtract)"),
    variant_id: Optional[int] = Query(None, description="Variant ID if applicable"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Update product inventory (Admin only)."""
    service = get_product_service(db)
    product = await service.update_inventory(product_id, quantity_change, variant_id)
    return ProductResponse.model_validate(product)
