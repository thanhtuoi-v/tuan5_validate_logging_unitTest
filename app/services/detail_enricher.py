import asyncio
from typing import Optional, Dict, Any
import httpx
from selectolax.parser import HTMLParser
from app.core.logging import get_logger
import app.crud.vod as crud_vod
from app.schemas.vod import VodCreate, VodUpdate, VodResponse

logger = get_logger(__name__)


class CrawlerDetailMovie:
    """Service để enrich chi tiết phim on-demand"""
    ACTORS_BASE_URL = "https://api.rophim.me/v1/movie/casts/"
    TIMEOUT = 15.0
    
    def __init__(self):
        pass
    
    async def crawl_movie_details(self, movie_id: str) -> VodResponse:
        """
        Enrich chi tiết cho 1 phim cụ thể
        Args:
            movie_id: ID của phim trong database
        Returns:
            Dict chứa thông tin đầy đủ của phim
        """
        try:
            # 1. Lấy thông tin phim từ DB
            movie = await crud_vod.get_vod(movie_id)
            if not movie:
                raise ValueError(f"Movie not found: {movie_id}")
            
            # 2. Check xem đã có director/actors chưa
            needs_enrichment = (
                (not movie.director or movie.director in [None, "", []]) or 
                (not movie.actors or movie.actors in [None, "", []])
            )
            
            if needs_enrichment and movie.url:
                logger.info(f"Enriching details for movie: {movie.title}")
                
                # 3. Scrape director và actors
                async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
                    director = await self._scrape_director(client, movie.url)
                    actors = await self._scrape_actors(client, movie.movie_id)
                
                # 4. Update database
                update_data = {}
                if director and not movie.director:
                    update_data["director"] = director
                if actors and not movie.actors:
                    update_data["actors"] = actors
                
                if update_data:
                    vod_update = VodUpdate(**update_data)
                    await crud_vod.update_vod(movie_id, vod_update)
                    logger.info(f"Updated movie {movie.title} with: {list(update_data.keys())}")
                    
                    # Refresh movie data
                    movie = await crud_vod.get_vod(movie_id)
            
            # 5. Return full movie details
            return movie
            
        except Exception as e:
            logger.error(f"Error enriching movie {movie_id}: {e}", exc_info=True)
            raise
    
    async def _scrape_director(self, client: httpx.AsyncClient, url: str) -> Optional[str]:
        """Scrape director từ movie URL"""
        try:
            response = await client.get(url)
            response.raise_for_status()
            parser = HTMLParser(response.text)
            detail_lines = parser.css('.detail-more .detail-line')
            for line in detail_lines:
                title_element = line.css_first('.de-title')
                if title_element and 'đạo diễn' in title_element.text().lower():
                    director_link = line.css_first('.de-value a')
                    if director_link:
                        return director_link.text().strip()
            return None
            
        except Exception as e:
            logger.error(f"Error scraping director from {url}: {e}")
            return None
    
    async def _scrape_actors(self, client: httpx.AsyncClient, movie_id: str) -> Optional[list]:
        """
        Scrape actors từ API rophim.me
        Args:
            client: httpx AsyncClient
            movie_id: ID của phim trên rophim (ví dụ: V5wSagoz)
        Returns:
            List actors hoặc None nếu không có
        """
        try:
            # Gọi API để lấy cast của phim
            api_url = f"{self.ACTORS_BASE_URL}{movie_id}"
            logger.info(f"Fetching actors from API: {api_url}")
            
            response = await client.get(api_url)
            response.raise_for_status()
            
            data = response.json()
            
            # Kiểm tra structure của response
            if not data or not data.get("status") or "result" not in data:
                logger.warning(f"No valid data found in API response for movie {movie_id}")
                return None
            
            cast_list = data["result"]
            
            if not isinstance(cast_list, list) or not cast_list:
                logger.warning(f"No cast list found for movie {movie_id}")
                return None
            
            # Xử lý danh sách cast
            actors = []
            
            for cast_item in cast_list:
                if not isinstance(cast_item, dict):
                    continue
                    
                cast_info = cast_item.get("cast", {})
                
                actor_name = None
                
                if isinstance(cast_info, dict):
                    actor_name = cast_info.get("name")
                
                if actor_name and isinstance(actor_name, str):
                    actor_name = actor_name.strip()
                    actors.append(actor_name)
            
            if actors:
                logger.info(f"Found {len(actors)} actors for movie {movie_id}: {actors[:3]}...")
                return actors
            else:
                logger.warning(f"No actors found for movie {movie_id}")
                return None
                
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Movie {movie_id} not found in API")
            else:
                logger.error(f"HTTP error fetching actors for {movie_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error fetching actors for movie {movie_id}: {e}")
            return None
        
            
