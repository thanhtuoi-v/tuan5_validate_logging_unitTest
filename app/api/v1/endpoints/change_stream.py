from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from typing import Dict, Any
from app.core.logging import get_logger
from app.api.v1.dependencies import get_change_stream_service
from app.services.change_stream import ChangeStreamService

router = APIRouter()
logger = get_logger(__name__)


@router.post("/change_stream/start")
async def start_change_stream(
    background_tasks: BackgroundTasks,
    service: ChangeStreamService = Depends(get_change_stream_service)
):
    """
    Bắt đầu Change Stream để theo dõi MongoDB và cập nhật Redis
    """
    try:
        status = await service.get_status()
        
        if status["is_running"]:
            return {
                "message": "Change Stream is already running",
                "status": status
            }
        
       
        background_tasks.add_task(service.start_watching)
        
        logger.info("Change Stream started in background")
        
        return {
            "message": "Change Stream started successfully",
            "status": "starting"
        }
        
    except Exception as e:
        logger.error(f"Failed to start Change Stream: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to start Change Stream")


@router.post("/change_stream/stop")
async def stop_change_stream(
    service: ChangeStreamService = Depends(get_change_stream_service)
):
    """
    Dừng Change Stream
    """
    try:
        await service.stop_watching()
        
        logger.info("Change Stream stopped")
        
        return {
            "message": "Change Stream stopped successfully",
            "status": "stopped"
        }
        
    except Exception as e:
        logger.error(f"Failed to stop Change Stream: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to stop Change Stream")


@router.get("/change_stream/status")
async def get_change_stream_status(
    service: ChangeStreamService = Depends(get_change_stream_service)
) -> Dict[str, Any]:
    """
    Lấy trạng thái hiện tại của Change Stream
    """
    try:
        status = await service.get_status()
        
        return {
            "change_stream": status,
            "message": "Status retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get Change Stream status: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get status")
