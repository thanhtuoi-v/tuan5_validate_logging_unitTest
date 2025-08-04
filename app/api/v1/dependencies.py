from app.services.crawler import CrawlerService

_crawler_instance = None

def get_crawler_service() -> CrawlerService:
    """
    Get singleton instance của CrawlerService
    """
    global _crawler_instance
    if _crawler_instance is None:
        _crawler_instance = CrawlerService()
    return _crawler_instance