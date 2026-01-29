# app/api/v1/endpoints/categories.py
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from slugify import slugify

from app.db.session import get_db, get_db_read_only
from app.models.category import Category
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryTreeResponse
)
from app.schemas.base import MessageResponse
from app.cache.cache_manager import cache_manager
from app.core.security import get_current_admin

router = APIRouter()


@router.get("", response_model=List[CategoryResponse])
async def list_categories(
    parent_id: Optional[int] = Query(None, description="Filter by parent category"),
    include_inactive: bool = Query(False, description="Include inactive categories"),
    db: AsyncSession = Depends(get_db_read_only)
):
    """List all categories."""
    # Try cache first
    if not parent_id and not include_inactive:
        cached = await cache_manager.client.get("categories:list")
        if cached:
            return cached
    
    query = select(Category).where(Category.is_deleted == False)
    
    if parent_id is not None:
        query = query.where(Category.parent_id == parent_id)
    else:
        query = query.where(Category.parent_id == None)  # Top-level categories
    
    if not include_inactive:
        query = query.where(Category.is_active == True)
    
    query = query.order_by(Category.display_order, Category.name)
    
    result = await db.execute(query)
    categories = result.scalars().all()
    
    response = [CategoryResponse.model_validate(c) for c in categories]
    
    # Cache top-level categories
    if not parent_id and not include_inactive:
        await cache_manager.client.set("categories:list", response, expire=3600)
    
    return response


@router.get("/tree", response_model=List[CategoryTreeResponse])
async def get_category_tree(
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get full category tree with nested children."""
    # Try cache
    cached = await cache_manager.get_category_tree()
    if cached:
        return cached
    
    # Get all active categories
    result = await db.execute(
        select(Category)
        .where(
            and_(
                Category.is_deleted == False,
                Category.is_active == True
            )
        )
        .order_by(Category.display_order, Category.name)
    )
    categories = result.scalars().all()
    
    # Build tree
    def build_tree(parent_id: Optional[int] = None) -> List[dict]:
        tree = []
        for cat in categories:
            if cat.parent_id == parent_id:
                children = build_tree(cat.id)
                cat_dict = CategoryTreeResponse.model_validate(cat).model_dump()
                cat_dict["children"] = children
                tree.append(cat_dict)
        return tree
    
    tree = build_tree()
    
    # Cache tree
    await cache_manager.set_category_tree(tree)
    
    return tree


@router.get("/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: int,
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get category by ID."""
    cached = await cache_manager.get_category(category_id)
    if cached:
        return CategoryResponse(**cached)
    
    result = await db.execute(
        select(Category)
        .options(selectinload(Category.children))
        .where(
            and_(
                Category.id == category_id,
                Category.is_deleted == False
            )
        )
    )
    category = result.scalar_one_or_none()
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {category_id} not found"
        )
    
    # Cache result
    await cache_manager.set_category(category_id, category.to_dict())
    
    return CategoryResponse.model_validate(category)


@router.get("/slug/{slug}", response_model=CategoryResponse)
async def get_category_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db_read_only)
):
    """Get category by slug."""
    result = await db.execute(
        select(Category)
        .options(selectinload(Category.children))
        .where(
            and_(
                Category.slug == slug,
                Category.is_deleted == False
            )
        )
    )
    category = result.scalar_one_or_none()
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with slug '{slug}' not found"
        )
    
    return CategoryResponse.model_validate(category)


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    category_data: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_admin)
):
    """Create a new category (Admin only)."""
    # Generate slug
    slug = category_data.slug or slugify(category_data.name)
    
    # Check slug uniqueness
    existing = await db.execute(
        select(Category).where(Category.slug == slug)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category with slug '{slug}' already exists"
        )
    
    # Validate parent if provided
    if category_data.parent_id:
        parent = await db.get(Category, category_data.parent_id)
        if not parent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Parent category with ID {category_data.parent_id} not found"
            )
    
    category = Category(
        **category_data.model_dump(exclude={"slug"}),
        slug=slug
    )
    
    db.add(category)
    await db.commit()
    await db.refresh(category)
    
    # Invalidate cache
    await cache_manager.invalidate_all_categories()
    
    return CategoryResponse.model_validate(category)


@router.patch("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: int,
    update_data: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_admin)
):
    """Update a category (Admin only)."""
    category = await db.get(Category, category_id)
    
    if not category or category.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {category_id} not found"
        )
    
    update_dict = update_data.model_dump(exclude_unset=True)
    
    # Generate new slug if name changed
    if "name" in update_dict and "slug" not in update_dict:
        update_dict["slug"] = slugify(update_dict["name"])
    
    # Check slug uniqueness
    if "slug" in update_dict:
        existing = await db.execute(
            select(Category).where(
                and_(
                    Category.slug == update_dict["slug"],
                    Category.id != category_id
                )
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category with slug '{update_dict['slug']}' already exists"
            )
    
    for field, value in update_dict.items():
        setattr(category, field, value)
    
    await db.commit()
    await db.refresh(category)
    
    # Invalidate cache
    await cache_manager.invalidate_category(category_id, category.slug)
    
    return CategoryResponse.model_validate(category)


@router.delete("/{category_id}", response_model=MessageResponse)
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_admin)
):
    """Delete a category (Admin only)."""
    category = await db.get(Category, category_id)
    
    if not category or category.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {category_id} not found"
        )
    
    # Soft delete
    category.is_deleted = True
    category.is_active = False
    
    await db.commit()
    
    # Invalidate cache
    await cache_manager.invalidate_category(category_id, category.slug)
    
    return MessageResponse(message=f"Category {category_id} deleted successfully")
