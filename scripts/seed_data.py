# scripts/seed_data.py
import asyncio
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
from app.models.category import Category
from app.models.product import Product, ProductImage, ProductStatus
from app.models.user import User, UserRole
from app.core.security import get_password_hash


async def seed_categories(session: AsyncSession) -> dict:
    """Seed categories."""
    categories = [
        {
            "name": "Electronics",
            "slug": "electronics",
            "description": "Electronic devices and accessories",
            "children": [
                {"name": "Smartphones", "slug": "smartphones"},
                {"name": "Laptops", "slug": "laptops"},
                {"name": "Accessories", "slug": "accessories"},
            ]
        },
        {
            "name": "Clothing",
            "slug": "clothing",
            "description": "Fashion and apparel",
            "children": [
                {"name": "Men's", "slug": "mens"},
                {"name": "Women's", "slug": "womens"},
                {"name": "Kids", "slug": "kids"},
            ]
        },
        {
            "name": "Home & Garden",
            "slug": "home-garden",
            "description": "Home decor and garden supplies",
            "children": [
                {"name": "Furniture", "slug": "furniture"},
                {"name": "Kitchen", "slug": "kitchen"},
                {"name": "Garden", "slug": "garden"},
            ]
        },
    ]
    
    category_map = {}
    
    for cat_data in categories:
        children = cat_data.pop("children", [])
        category = Category(**cat_data, is_active=True)
        session.add(category)
        await session.flush()
        category_map[cat_data["slug"]] = category.id
        
        for child_data in children:
            child = Category(**child_data, parent_id=category.id, is_active=True)
            session.add(child)
            await session.flush()
            category_map[child_data["slug"]] = child.id
    
    await session.commit()
    print(f"✅ Created {len(category_map)} categories")
    return category_map


async def seed_products(session: AsyncSession, category_map: dict):
    """Seed products."""
    products = [
        {
            "name": "iPhone 15 Pro",
            "slug": "iphone-15-pro",
            "sku": "IPHONE-15-PRO",
            "description": "The latest iPhone with advanced features.",
            "short_description": "A17 Pro chip, titanium design",
            "price": Decimal("999.99"),
            "compare_at_price": Decimal("1099.99"),
            "quantity": 50,
            "category_slug": "smartphones",
            "brand": "Apple",
            "is_featured": True,
            "status": ProductStatus.ACTIVE,
            "images": [
                {"url": "https://example.com/iphone-1.jpg", "is_primary": True},
                {"url": "https://example.com/iphone-2.jpg"},
            ]
        },
        {
            "name": "MacBook Pro 16\"",
            "slug": "macbook-pro-16",
            "sku": "MBP-16-M3",
            "description": "Powerful laptop for professionals.",
            "price": Decimal("2499.99"),
            "quantity": 30,
            "category_slug": "laptops",
            "brand": "Apple",
            "is_featured": True,
            "status": ProductStatus.ACTIVE,
        },
        {
            "name": "Samsung Galaxy S24 Ultra",
            "slug": "samsung-galaxy-s24-ultra",
            "sku": "SAMSUNG-S24-ULTRA",
            "description": "Ultimate Android smartphone experience.",
            "price": Decimal("1199.99"),
            "quantity": 40,
            "category_slug": "smartphones",
            "brand": "Samsung",
            "status": ProductStatus.ACTIVE,
        },
        {
            "name": "Sony WH-1000XM5",
            "slug": "sony-wh-1000xm5",
            "sku": "SONY-WH1000XM5",
            "description": "Industry-leading noise cancelling headphones.",
            "price": Decimal("349.99"),
            "quantity": 100,
            "category_slug": "accessories",
            "brand": "Sony",
            "is_featured": True,
            "status": ProductStatus.ACTIVE,
        },
        {
            "name": "Men's Classic T-Shirt",
            "slug": "mens-classic-tshirt",
            "sku": "TSHIRT-M-001",
            "description": "Comfortable cotton t-shirt for everyday wear.",
            "price": Decimal("29.99"),
            "quantity": 200,
            "category_slug": "mens",
            "brand": "BasicWear",
            "status": ProductStatus.ACTIVE,
            "attributes": {"sizes": ["S", "M", "L", "XL"], "colors": ["White", "Black", "Navy"]}
        },
    ]
    
    for prod_data in products:
        images_data = prod_data.pop("images", [])
        category_slug = prod_data.pop("category_slug", None)
        
        if category_slug and category_slug in category_map:
            prod_data["category_id"] = category_map[category_slug]
        
        product = Product(**prod_data)
        session.add(product)
        await session.flush()
        
        for idx, img_data in enumerate(images_data):
            image = ProductImage(
                product_id=product.id,
                display_order=idx,
                **img_data
            )
            session.add(image)
    
    await session.commit()
    print(f"✅ Created {len(products)} products")


async def seed_users(session: AsyncSession):
    """Seed users."""
    users = [
        {
            "email": "admin@ecommerce.com",
            "password": "admin123",
            "first_name": "Admin",
            "last_name": "User",
            "role": UserRole.ADMIN,
            "is_verified": True,
        },
        {
            "email": "customer@example.com",
            "password": "customer123",
            "first_name": "John",
            "last_name": "Doe",
            "role": UserRole.CUSTOMER,
            "is_verified": True,
        },
    ]
    
    for user_data in users:
        password = user_data.pop("password")
        user = User(
            **user_data,
            hashed_password=get_password_hash(password),
            is_active=True
        )
        session.add(user)
    
    await session.commit()
    print(f"✅ Created {len(users)} users")


async def main():
    """Run seed data."""
    print("🌱 Starting database seed...")
    
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        await seed_users(session)
        category_map = await seed_categories(session)
        await seed_products(session, category_map)
    
    await engine.dispose()
    print("✅ Database seed completed!")


if __name__ == "__main__":
    asyncio.run(main())
