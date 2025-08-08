from fastapi import APIRouter, HTTPException, status, Response, Query
from typing import List, Optional, Dict, Any
import json
from app.schemas.vod import VodCreate, VodResponse, VodUpdate, PaginatedResponse, VodListResponse
import app.crud.vod as crud_vod
from app.utils.cache import get_or_set_cache
from app.core.logging import get_logger
from app.db.indexes import create_indexes, get_indexes
from app.services.detail_enricher import CrawlerDetailMovie
from app.db.redis_client import redis_client


router = APIRouter()
logger = get_logger(__name__)

@router.get("/vods", response_model=PaginatedResponse[VodListResponse])
async def read_vods(
    search: Optional[str] = Query(None, description="Tìm kiếm theo tên video"),
    page: int = Query(1, ge=1, description="Số trang"),
    limit: int = Query(10, ge=1, le=50, description="Số item mỗi trang"),
    sort_by: str = Query("release_year", description="Sắp xếp theo field")
):
    try:
        # Tính skip từ page
        skip = (page - 1) * limit
        
        if search:
            logger.info(f"Searching VODs with query: '{search}' (page: {page}, limit: {limit})")
        else:
            logger.info(f"Fetching VODs (page: {page}, limit: {limit})")
            
        async def fetch_movies(): 
            result = await crud_vod.list_vods(search=search, limit=limit, skip=skip, sort_by=sort_by)
            log_msg = f"Fetched {len(result)} VODs from database (page: {page})"
            if search:
                log_msg += f" for search: '{search}'"
            logger.debug(log_msg)
            return result
        
        async def fetch_total():
            return await crud_vod.count_vods(search=search)
        
        # Cache key bao gồm pagination params
        cache_key_movies = f"vods:search:{search}:page:{page}:limit:{limit}:sort:{sort_by}" if search else f"vods:all:page:{page}:limit:{limit}:sort:{sort_by}"
        cache_key_total = f"vods:total:search:{search}" if search else "vods:total"

        # Cache TTL khác nhau: search ngắn hơn, list normal lâu hơn
        ttl = 300 if not search else 120  # 5 phút vs 2 phút

        # Fetch both movies and total count
        movies_data = await get_or_set_cache(cache_key_movies, fetch_movies, ttl=ttl)
        total = await get_or_set_cache(cache_key_total, fetch_total, ttl=ttl)

        # Convert raw data to VodListResponse if from cache
        if isinstance(movies_data, list) and len(movies_data) > 0:
            if isinstance(movies_data[0], dict):
                movies = [VodListResponse(**item) for item in movies_data]
            else:
                movies = movies_data  
        else:
            movies = movies_data

        log_msg = f"Retrieved {len(movies)} VODs from {total} total"
        if search:
            log_msg += f" matching '{search}'"
        logger.info(log_msg)

        # Return PaginatedResponse
        return PaginatedResponse.create(
            items=movies,
            total=total,
            page=page,
            limit=limit
        )
    except Exception as e:
        logger.error(f"Failed to fetch VODs: {str(e)}", exc_info=True)
        raise 


@router.get("/vods/latest", response_model=PaginatedResponse[VodListResponse])
async def get_latest_vods_from_cache(
    limit: int = Query(20, ge=1, le=20, description="Số phim mới nhất")
):
    """
    Lấy danh sách phim mới nhất từ Redis cache (real-time updated by Change Stream)
    """
    try:
        logger.info(f"Fetching {limit} latest movies from Redis cache")
        
        async def fetch_latest_movies():
            """Fallback function để lấy từ MongoDB nếu Redis empty"""
            result = await crud_vod.list_vods(limit=limit, skip=0, sort_by="release_year")
            logger.info(f"Fallback: Retrieved {len(result)} movies from MongoDB")
            return result
        
       
        cache_key = "movies:latest"
        ttl = 3600  # 1 hour TTL
        
        cached_data = await get_or_set_cache(cache_key, fetch_latest_movies, ttl)
        
        # Handle different data types from cache vs database
        if isinstance(cached_data, list) and len(cached_data) > 0:
            # Check if data is from cache (dict) or database (VodListResponse)
            if isinstance(cached_data[0], dict):
                # Data from Redis cache - convert to VodListResponse
                limited_movies = cached_data[:limit]
                movies = [VodListResponse(**item) for item in limited_movies]
                total = len(cached_data)
                logger.info(f"Retrieved {len(movies)} movies from Redis cache")
            else:
                # Data from MongoDB fallback - already VodListResponse
                limited_movies = cached_data[:limit]
                movies = limited_movies
                total = len(cached_data)
                logger.info(f"Retrieved {len(movies)} movies from MongoDB fallback")
        else:
            movies = []
            total = 0
            logger.info("No movies found")
        
        return PaginatedResponse.create(
            items=movies,
            total=total,
            page=1,
            limit=limit
        )
            
    except Exception as e:
        logger.error(f"Error fetching latest movies: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch latest movies")


@router.get("/vods/{vod_id}",response_model=VodResponse)
async def read_doc(vod_id:str):
    try:
        logger.info(f"Fetching VOD with ID: {vod_id}")
        movie_details = CrawlerDetailMovie()
        vod = await movie_details.crawl_movie_details(vod_id)
        # vod = await crud_vod.get_vod(vod_id)
        if not vod:
            logger.warning(f"VOD not found: {vod_id}")
            raise HTTPException(status_code=404, detail="VOD not found")
        logger.info(f"Retrieved VOD: {vod_id}")
        return vod
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching VOD {vod_id}: {str(e)}", exc_info=True)
        raise

@router.post("/vods", response_model=VodResponse, status_code=status.HTTP_201_CREATED)
async def create_vod(v: VodCreate):
    try:
        logger.info(f"Creating new VOD: '{v.title}'")
        result = await crud_vod.create_vod(v)
        logger.info(f"Created VOD with ID: {result.id}")
        return result
    except Exception as e:
        logger.error(f"Failed to create VOD '{v.title}': {str(e)}", exc_info=True)
        raise

@router.put("/vods/{vod_id}", response_model=VodResponse,status_code=status.HTTP_202_ACCEPTED)
async def update_vod(vod_id: str, v: VodUpdate):
    try: 
        logger.info(f"Udating VOD: {vod_id}")
        upd = await crud_vod.update_vod(vod_id, v)
        if not upd:
            logger.warning(f"VOD not found for update: {vod_id}")
            raise HTTPException(status_code=404, detail="VOD not found")
        logger.info(f"Updated VOD: {vod_id}")
        return upd
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update VOD {vod_id}: {str(e)}", exc_info=True)
        raise



@router.delete("/vods/{vod_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vod(vod_id: str):
    try:
        logger.info(f"Deleteting VOD: {vod_id}")
        success = await crud_vod.delete_vod(vod_id)
        if not success:
            logger.warning(f"VOD not found for deletion: {vod_id}")
            raise HTTPException(status_code=404, detail="VOD not found")
        logger.info(f"Deleted VOD: {vod_id}")
        return
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete VOD {vod_id}: {str(e)}", exc_info=True)
        raise

# Admin endpoints để quản lý indexes
@router.post("/admin/indexes", status_code=status.HTTP_201_CREATED)
async def create_database_indexes():
    """
    Tạo indexes cho database để tối ưu performance
    """
    try:
        logger.info("Creating database indexes")
        await create_indexes()
        logger.info("Database indexes created successfully")
        return {"message": "Indexes created successfully"}
    except Exception as e:
        logger.error(f"Failed to create indexes: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create indexes")

@router.get("/admin/indexes")
async def list_database_indexes():
    """
    Lấy danh sách indexes hiện tại
    """
    try:
        logger.info("Fetching database indexes")
        indexes = await get_indexes()
        return {"indexes": indexes}
    except Exception as e:
        logger.error(f"Failed to get indexes: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get indexes")