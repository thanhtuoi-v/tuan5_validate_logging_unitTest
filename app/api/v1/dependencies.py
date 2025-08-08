from app.services.crawler import CrawlerService
from app.services.change_stream import ChangeStreamService
from app.db.redis_client import redis_client
from app.db.mongodb import vod_collection

_crawler_instance = None
_change_stream_service = None

def get_crawler_service() -> CrawlerService:
    """
    Get singleton instance của CrawlerService
    """
    global _crawler_instance
    if _crawler_instance is None:
        _crawler_instance = CrawlerService()
    return _crawler_instance

def get_change_stream_service() -> ChangeStreamService:
    """Dependency provider for ChangeStreamService"""
    global _change_stream_service
    if _change_stream_service is None:
        _change_stream_service = ChangeStreamService()
    return _change_stream_service

# def get_redis_client():
#     """Dependency provider for Redis client"""
#     return redis_client

# def get_vod_collection():
#     """Dependency provider for VOD collection"""
#     return vod_collection