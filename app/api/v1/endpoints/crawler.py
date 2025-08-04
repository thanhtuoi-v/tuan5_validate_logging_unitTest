from fastapi import APIRouter, HTTPException, status, BackgroundTasks, Depends
from typing import Dict, Any

from app.services.crawler import CrawlerService
from app.core.logging import get_logger
from app.api.v1.dependencies import get_crawler_service
import app.crud.vod as crud_vod

router = APIRouter()
logger = get_logger(__name__)


@router.post("/crawler/start", status_code=status.HTTP_202_ACCEPTED)
async def start_crawling(
    background_tasks: BackgroundTasks,
    max_pages: int = 10,
    crawler: CrawlerService = Depends(get_crawler_service)
):
    """
    Bắt đầu crawl dữ liệu phim từ rophim.me API trong background
    """
    try:
        # Check nếu đang crawl
        current_status = crawler.get_status()
        if current_status["status"] == "running":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Crawling is already running"
            )
        
        # Validate max_pages
        if max_pages < 1 or max_pages > 50:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="max_pages must be between 1 and 50"
            )
        
        # Start crawling trong background
        background_tasks.add_task(crawler.crawl_movies_api, max_pages)
        
        logger.info(f"Started crawling {max_pages} pages from rophim.me API in background")
        
        return {
            "message": f"Started crawling {max_pages} pages from rophim.me API",
            "max_pages": max_pages,
            "status": "started",
            "api_endpoint": "rophim.me"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start crawling: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start crawling process"
        )


@router.get("/crawler/status")
async def get_crawl_status(
    crawler: CrawlerService = Depends(get_crawler_service)
) -> Dict[str, Any]:
    """
    Lấy trạng thái hiện tại của crawling process
    """
    try:
        status_data = crawler.get_status()
        
        # Thêm progress percentage
        if status_data["total_pages"] > 0:
            progress = status_data["processed_pages"] / status_data["total_pages"] * 100
            status_data["progress_percent"] = round(progress, 2)
        else:
            status_data["progress_percent"] = 0
        
        return status_data
        
    except Exception as e:
        logger.error(f"Failed to get crawl status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get crawl status"
        )


@router.get("/crawler/stats")
async def get_crawl_stats() -> Dict[str, Any]:
    """
    Lấy thống kê tổng quan về crawled data
    """
    try:
        total_movies = await crud_vod.count_vods()
        
        return {
            "total_movies_in_db": total_movies,
            "api_source": "rophim.me",
        }
        
    except Exception as e:
        logger.error(f"Failed to get crawl stats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get crawl statistics"
        )
