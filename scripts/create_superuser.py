# scripts/create_superuser.py
import asyncio
import sys
from getpass import getpass
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
from app.models.user import User, UserRole
from app.core.security import get_password_hash


async def create_superuser():
    """Create a superuser interactively."""
    print("Create Superuser")
    print("-" * 40)
    
    email = input("Email: ").strip()
    if not email:
        print("Error: Email is required")
        sys.exit(1)
    
    first_name = input("First Name: ").strip()
    last_name = input("Last Name: ").strip()
    
    password = getpass("Password: ")
    password_confirm = getpass("Confirm Password: ")
    
    if password != password_confirm:
        print("Error: Passwords do not match")
        sys.exit(1)
    
    if len(password) < 8:
        print("Error: Password must be at least 8 characters")
        sys.exit(1)
    
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Check if email exists
        result = await session.execute(
            select(User).where(User.email == email.lower())
        )
        if result.scalar_one_or_none():
            print(f"Error: User with email '{email}' already exists")
            sys.exit(1)
        
        # Create superuser
        user = User(
            email=email.lower(),
            hashed_password=get_password_hash(password),
            first_name=first_name or "Super",
            last_name=last_name or "Admin",
            role=UserRole.SUPER_ADMIN,
            is_active=True,
            is_verified=True
        )
        
        session.add(user)
        await session.commit()
        
        print(f"\n✅ Superuser created successfully!")
        print(f"   Email: {email}")
        print(f"   Role: {UserRole.SUPER_ADMIN}")
    
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_superuser())
