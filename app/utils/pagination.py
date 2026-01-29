# app/utils/pagination.py
from typing import TypeVar, Generic, List
from pydantic import BaseModel

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Pagination parameters."""
    
    page: int = 1
    page_size: int = 20
    
    def __init__(self, page: int = 1, page_size: int = 20, **kwargs):
        super().__init__(page=max(1, page), page_size=max(1, min(100, page_size)), **kwargs)
    
    @property
    def offset(self) -> int:
        """Calculate offset for database queries."""
        return (self.page - 1) * self.page_size
    
    @property
    def limit(self) -> int:
        """Get limit for database queries."""
        return self.page_size


def paginate(items: List[T], total: int, page: int, page_size: int) -> dict:
    """Create paginated response."""
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1
    }
