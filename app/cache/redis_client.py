# app/cache/redis_client.py
import json
from typing import Any, Optional, Union
from datetime import timedelta
import redis.asyncio as redis
from redis.asyncio import ConnectionPool

from app.core.config import settings


class RedisClient:
    """Async Redis client with connection pooling."""
    
    def __init__(self):
        self.pool: Optional[ConnectionPool] = None
        self.client: Optional[redis.Redis] = None
    
    async def connect(self) -> None:
        """Initialize Redis connection pool."""
        self.pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=20,
            decode_responses=True
        )
        self.client = redis.Redis(connection_pool=self.pool)
        
        # Test connection
        await self.client.ping()
        print("✅ Redis connected successfully")
    
    async def disconnect(self) -> None:
        """Close Redis connections."""
        if self.client:
            await self.client.close()
        if self.pool:
            await self.pool.disconnect()
        print("❌ Redis disconnected")
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        try:
            value = await self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            print(f"Redis GET error: {e}")
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[Union[int, timedelta]] = None
    ) -> bool:
        """Set value in cache with optional expiration."""
        try:
            serialized = json.dumps(value, default=str)
            if expire is None:
                expire = settings.REDIS_CACHE_EXPIRE
            
            await self.client.set(key, serialized, ex=expire)
            return True
        except Exception as e:
            print(f"Redis SET error: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        try:
            await self.client.delete(key)
            return True
        except Exception as e:
            print(f"Redis DELETE error: {e}")
            return False
    
    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching pattern."""
        try:
            cursor = 0
            deleted_count = 0
            
            while True:
                cursor, keys = await self.client.scan(
                    cursor=cursor,
                    match=pattern,
                    count=100
                )
                if keys:
                    await self.client.delete(*keys)
                    deleted_count += len(keys)
                
                if cursor == 0:
                    break
            
            return deleted_count
        except Exception as e:
            print(f"Redis DELETE_PATTERN error: {e}")
            return 0
    
    async def exists(self, key: str) -> bool:
        """Check if key exists."""
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            print(f"Redis EXISTS error: {e}")
            return False
    
    async def incr(self, key: str) -> int:
        """Increment value."""
        try:
            return await self.client.incr(key)
        except Exception as e:
            print(f"Redis INCR error: {e}")
            return 0
    
    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration on key."""
        try:
            return await self.client.expire(key, seconds)
        except Exception as e:
            print(f"Redis EXPIRE error: {e}")
            return False
    
    async def ttl(self, key: str) -> int:
        """Get TTL of key."""
        try:
            return await self.client.ttl(key)
        except Exception as e:
            print(f"Redis TTL error: {e}")
            return -1
    
    # Hash operations for complex data
    async def hget(self, name: str, key: str) -> Optional[Any]:
        """Get hash field."""
        try:
            value = await self.client.hget(name, key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            print(f"Redis HGET error: {e}")
            return None
    
    async def hset(self, name: str, key: str, value: Any) -> bool:
        """Set hash field."""
        try:
            serialized = json.dumps(value, default=str)
            await self.client.hset(name, key, serialized)
            return True
        except Exception as e:
            print(f"Redis HSET error: {e}")
            return False
    
    async def hgetall(self, name: str) -> dict:
        """Get all hash fields."""
        try:
            data = await self.client.hgetall(name)
            return {k: json.loads(v) for k, v in data.items()}
        except Exception as e:
            print(f"Redis HGETALL error: {e}")
            return {}
    
    async def hdel(self, name: str, *keys: str) -> int:
        """Delete hash fields."""
        try:
            return await self.client.hdel(name, *keys)
        except Exception as e:
            print(f"Redis HDEL error: {e}")
            return 0


# Global Redis client instance
redis_client = RedisClient()


async def get_redis() -> RedisClient:
    """Dependency for getting Redis client."""
    return redis_client
