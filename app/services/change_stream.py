import asyncio
import json
from typing import Dict, Any, Optional
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.logging import get_logger
import app.db.mongodb as db
from app.db.redis_client import redis_client
from app.schemas.vod import VodResponse

logger = get_logger(__name__)


class ChangeStreamService:
    """Service để theo dõi MongoDB Change Stream và cập nhật Redis cache"""
    
    def __init__(self):
        self.redis_client = redis_client
        self.collection = db.vod_collection
        self.is_running = False
        self.watch_task = None
        
    async def initialize(self):
        """Khởi tạo connections"""
        try:
            logger.info("ChangeStreamService initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize ChangeStreamService: {e}")
            raise
    
    async def start_watching(self):
        """Bắt đầu theo dõi Change Stream"""
        if self.is_running:
            logger.warning("Change stream is already running")
            return
            
        try:
            await self.initialize()
            self.is_running = True
            
            # Tạo pipeline theo dõi insert operations
            pipeline = [
                {"$match": {"operationType": "insert"}}
            ]
            
            logger.info("Starting MongoDB Change Stream monitoring...")
            
            # Bắt đầu theo dõi collection vods
            async with self.collection.watch(pipeline) as stream:
                logger.info("Change Stream started successfully")
                
                async for change in stream:
                    if not self.is_running:
                        break
                        
                    try:
                        await self._handle_change_event(change)
                    except Exception as e:
                        logger.error(f"Error handling change event: {e}", exc_info=True)
                        
        except Exception as e:
            logger.error(f"Change Stream error: {e}", exc_info=True)
        finally:
            self.is_running = False
            logger.info("Change Stream stopped")
    
    async def _handle_change_event(self, change: Dict[str, Any]):
        """Xử lý sự kiện thay đổi từ Change Stream"""
        try:
            operation_type = change.get("operationType")
            
            if operation_type == "insert":
                # Lấy document mới được insert
                full_document = change.get("fullDocument")
                if full_document:
                    logger.info(f"New movie inserted: {full_document.get('title', 'Unknown')}")
                    
                    # Cập nhật Redis cache
                    await self._update_redis_cache(full_document)
                    
        except Exception as e:
            logger.error(f"Error processing change event: {e}", exc_info=True)
    
    async def _update_redis_cache(self, movie_data: Dict[str, Any]):
        """Cập nhật Redis cache với phim mới"""
        try:
            vod_response = VodResponse(**movie_data)
            movie_dict = vod_response.model_dump()
            latest_movies_key = "movies:latest"
            
            # Lấy danh sách hiện tại từ Redis
            current_list = await self.redis_client.get(latest_movies_key)
            
            if current_list:
                movies_list = json.loads(current_list)
            else:
                movies_list = []
            
            # Thêm phim mới vào đầu danh sách
            movies_list.insert(0, movie_dict)
            
            # Giới hạn danh sách chỉ 20 phim mới nhất
            if len(movies_list) > 20:
                movies_list = movies_list[:20]
            
            await self.redis_client.setex(
                latest_movies_key,
                3600,  # TTL 1 hour
                json.dumps(movies_list, default=str)
            )
            
            logger.info(f"Updated Redis cache with new movie: {movie_data.get('title', 'Unknown')}")
            logger.debug(f"Current cache size: {len(movies_list)} movies")
            
            
        except Exception as e:
            logger.error(f"Error updating Redis cache: {e}", exc_info=True)
    
    
    async def stop_watching(self):
        """Dừng theo dõi Change Stream"""
        logger.info("Stopping Change Stream...")
        self.is_running = False
        
        if self.watch_task and not self.watch_task.done():
            self.watch_task.cancel()
            try:
                await self.watch_task
            except asyncio.CancelledError:
                pass
    
    async def get_status(self) -> Dict[str, Any]:
        """Lấy trạng thái hiện tại của Change Stream"""
        return {
            "is_running": self.is_running,
            "redis_connected": self.redis_client is not None,
            "database_connected": self.collection is not None
        }

