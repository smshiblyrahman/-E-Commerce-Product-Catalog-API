# E-Commerce Product Catalog API

A production-ready e-commerce backend built with FastAPI, PostgreSQL, and Redis.

A production-ready e-commerce backend built with FastAPI, PostgreSQL, and Redis.

## Features

- 🛍️ Product catalog with categories, variants, and images
- 🛒 Shopping cart with guest and authenticated user support
- 📦 Order management with status tracking
- 👤 User authentication and authorization
- 🔍 Advanced product search and filtering
- ⚡ Redis caching for improved performance
- 📊 Comprehensive API documentation
- 🧪 Full test coverage

## Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL (async with SQLAlchemy)
- **Cache**: Redis
- **Migrations**: Alembic
- **Authentication**: JWT tokens
- **Testing**: pytest

## Quick Start

### Prerequisites

- Python 3.11+
- Docker and Docker Compose
- PostgreSQL 16+
- Redis 7+

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd ecommerce-api
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

5. Start services with Docker Compose:
```bash
docker-compose up -d postgres redis
```

6. Run database migrations:
```bash
alembic upgrade head
```

7. Seed initial data (optional):
```bash
python scripts/seed_data.py
```

8. Create admin user:
```bash
python scripts/create_superuser.py
```

9. Start the API server:
```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

## API Documentation

- Swagger UI: http://localhost:8000/api/v1/docs
- ReDoc: http://localhost:8000/api/v1/redoc

## Project Structure

```
ecommerce-api/
├── app/
│   ├── api/v1/endpoints/    # API endpoints
│   ├── core/                # Core configuration
│   ├── db/                  # Database setup
│   ├── models/              # SQLAlchemy models
│   ├── schemas/             # Pydantic schemas
│   ├── services/            # Business logic
│   ├── cache/               # Redis caching
│   └── utils/               # Utilities
├── alembic/                 # Database migrations
├── tests/                   # Test files
├── scripts/                 # Utility scripts
└── main.py                  # Application entry point
```

## Development

### Running Tests

```bash
pytest
```

### Code Formatting

```bash
black app/
isort app/
```

### Database Migrations

Create a new migration:
```bash
alembic revision --autogenerate -m "description"
```

Apply migrations:
```bash
alembic upgrade head
```

## License

MIT
