from diskcache import Cache
import hashlib
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

class ResponseCache:
    """Cache LLM responses for faster repeated queries"""
    
    def __init__(self, cache_path: Path, ttl: int = 3600):
        self.cache = Cache(str(cache_path))
        self.ttl = ttl
        logger.info(f"Response cache initialized: {cache_path}")
    
    def _get_key(self, query: str, context: str = "") -> str:
        """Generate cache key"""
        combined = f"{query}|{context}"
        return hashlib.md5(combined.encode()).hexdigest()
    
    def get(self, query: str, context: str = "") -> Optional[dict]:
        """Get cached response"""
        key = self._get_key(query, context)
        response = self.cache.get(key)
        
        if response:
            logger.info(f"✅ Cache hit for query: {query[:50]}...")
            return response
        
        return None
    
    def set(self, query: str, response: dict, context: str = ""):
        """Cache response"""
        key = self._get_key(query, context)
        self.cache.set(key, response, expire=self.ttl)
        logger.debug(f"Cached response for: {query[:50]}...")
    
    def clear(self):
        """Clear cache"""
        self.cache.clear()
        logger.info("Cache cleared")