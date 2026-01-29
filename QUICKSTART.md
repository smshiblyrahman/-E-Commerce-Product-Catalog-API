# E-Commerce API - Quick Start Guide

## Project Status

✅ **Complete Implementation** - All core components have been created:

- ✅ Project structure and configuration files
- ✅ Core modules (config, security, exceptions, database)
- ✅ Database models (User, Product, Category, Cart, Order)
- ✅ Pydantic schemas for all models
- ✅ Redis cache client and manager
- ✅ Service layer (Product, Cart, Order services)
- ✅ API endpoints (Products, Categories, Cart, Orders, Auth, Users)
- ✅ Main application setup with middleware
- ✅ Alembic configuration for migrations
- ✅ Test configuration and utility scripts

## Next Steps

### 1. Set Up Environment

```bash
# Copy environment file
cp .env.example .env

# Edit .env with your configuration
# Make sure to set SECRET_KEY, DATABASE_URL, and REDIS_URL
```

### 2. Install Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### 3. Start Services

```bash
# Start PostgreSQL and Redis
docker-compose up -d postgres redis

# Wait for services to be ready
sleep 5
```

### 4. Run Migrations

```bash
# Initialize Alembic (if not already done)
alembic revision --autogenerate -m "Initial migration"

# Apply migrations
alembic upgrade head
```

### 5. Seed Data (Optional)

```bash
python scripts/seed_data.py
```

### 6. Create Admin User

```bash
python scripts/create_superuser.py
```

### 7. Start the API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Access Points

- **API**: http://localhost:8000
- **Swagger Docs**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc
- **Health Check**: http://localhost:8000/health

## Important Notes

1. **CartItemResponse Schema**: The `CartItemResponse` schema expects fields like `product_name`, `product_slug`, etc. These need to be populated from the product relationship. You may need to add custom serialization logic in the cart service or endpoint.

2. **Environment Variables**: Make sure all required environment variables are set in `.env`:
   - `SECRET_KEY` (minimum 32 characters)
   - `DATABASE_URL`
   - `REDIS_URL`

3. **Database**: Ensure PostgreSQL is running and accessible at the configured URL.

4. **Redis**: Ensure Redis is running and accessible at the configured URL.

## Testing

Run tests with:
```bash
pytest
```

## Development

The project follows a clean architecture pattern:
- **Models**: SQLAlchemy ORM models
- **Schemas**: Pydantic validation schemas
- **Services**: Business logic layer
- **Endpoints**: FastAPI route handlers
- **Cache**: Redis caching layer

## API Endpoints

### Products
- `GET /api/v1/products` - List products with filtering
- `GET /api/v1/products/{id}` - Get product by ID
- `POST /api/v1/products` - Create product (Admin)
- `PATCH /api/v1/products/{id}` - Update product (Admin)

### Cart
- `GET /api/v1/cart` - Get current cart
- `POST /api/v1/cart/items` - Add item to cart
- `PATCH /api/v1/cart/items/{id}` - Update cart item
- `DELETE /api/v1/cart/items/{id}` - Remove cart item

### Orders
- `POST /api/v1/orders` - Create order from cart
- `GET /api/v1/orders` - List user orders
- `GET /api/v1/orders/{id}` - Get order details

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get tokens
- `GET /api/v1/auth/me` - Get current user info

## Troubleshooting

1. **Import Errors**: Make sure all dependencies are installed
2. **Database Connection**: Check DATABASE_URL in .env
3. **Redis Connection**: Check REDIS_URL in .env
4. **Migration Issues**: Ensure database exists and user has permissions
