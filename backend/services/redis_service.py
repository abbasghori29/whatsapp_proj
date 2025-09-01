import redis
import json
from typing import Any, Optional
from config.settings import settings

class RedisService:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True
        )
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from Redis"""
        try:
            value = self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            print(f"Redis get error: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in Redis with optional TTL"""
        try:
            serialized_value = json.dumps(value)
            if ttl:
                return self.redis_client.setex(key, ttl, serialized_value)
            else:
                return self.redis_client.set(key, serialized_value)
        except Exception as e:
            print(f"Redis set error: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Delete key from Redis"""
        try:
            return self.redis_client.delete(key) > 0
        except Exception as e:
            print(f"Redis delete error: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists in Redis"""
        try:
            return self.redis_client.exists(key) > 0
        except Exception as e:
            print(f"Redis exists error: {e}")
            return False
    
    def set_conversation_state(self, tenant_id: int, whatsapp_number: str, state: dict) -> bool:
        """Set conversation state in Redis"""
        key = f"{settings.cache_key_prefix}conversation:{tenant_id}:{whatsapp_number}"
        return self.set(key, state, ttl=settings.cache_ttl)
    
    def get_conversation_state(self, tenant_id: int, whatsapp_number: str) -> Optional[dict]:
        """Get conversation state from Redis"""
        key = f"{settings.cache_key_prefix}conversation:{tenant_id}:{whatsapp_number}"
        return self.get(key)
    
    def set_agent_status(self, tenant_id: int, agent_id: int, status: str) -> bool:
        """Set agent status in Redis"""
        key = f"{settings.cache_key_prefix}agent:{tenant_id}:{agent_id}"
        return self.set(key, {"status": status, "last_seen": "now"}, ttl=300)  # 5 minutes
    
    def get_agent_status(self, tenant_id: int, agent_id: int) -> Optional[dict]:
        """Get agent status from Redis"""
        key = f"{settings.cache_key_prefix}agent:{tenant_id}:{agent_id}"
        return self.get(key)
    
    def set_typing_indicator(self, tenant_id: int, whatsapp_number: str, agent_id: int) -> bool:
        """Set typing indicator in Redis"""
        key = f"{settings.cache_key_prefix}typing:{tenant_id}:{whatsapp_number}"
        return self.set(key, {"agent_id": agent_id}, ttl=10)  # 10 seconds
    
    def get_typing_indicator(self, tenant_id: int, whatsapp_number: str) -> Optional[dict]:
        """Get typing indicator from Redis"""
        key = f"{settings.cache_key_prefix}typing:{tenant_id}:{whatsapp_number}"
        return self.get(key)

# Global Redis instance
redis_service = RedisService()
