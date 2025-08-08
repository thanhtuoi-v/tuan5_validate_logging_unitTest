import asyncio
import re
from typing import Optional, Dict, Any
from datetime import datetime
import httpx
from app.schemas.vod import VodCreate
from app.core.logging import get_logger
import app.crud.vod as crud_vod

logger = get_logger(__name__)


class CrawlerService:
    """Main crawler service for rophim.me API"""
    
    # Configuration constants
    API_BASE_URL = "https://api.rophim.me/v1/movie/filterV2"
    IMAGE_BASE_URL = "https://static.nutscdn.com/vimg/300-0/"
    MOVIE_BASE_URL = "https://www.rophim.me/phim/"
    TIMEOUT = 30.0
    DELAY_BETWEEN_REQUESTS = 1.0
    
    DEFAULT_PARAMS = {
        "q": "",
        "countries": "",
        "genres": "",
        "years": "",
        "custom_year": "",
        "quality": "",
        "type": 1,
        "status": "",
        "exclude_status": "Upcoming",
        "versions": "",
        "rating": "",
        "networks": "",
        "productions": "",
        "sort": "release_date",
        "page": ""
    }
    
    def __init__(self):
        """Initialize crawler with metrics tracking"""
        self.status = {
            "total_pages": 0,
            "start_page": 1,
            "end_page": 1,
            "processed_pages": 0,
            "failed_pages": 0,
            "total_movies": 0,
            "successful_movies": 0,
            "failed_movies": 0,
            "status": "idle",
            # "current_page": None,
            "start_time": None,
            "end_time": None,
            "errors": []
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Get current crawling status"""
        return self.status.copy()
    
    def reset_status(self):
        """Reset crawler status to idle"""
        self.status = {
            "total_pages": 0,
            "start_page": 1,
            "end_page": 1,
            "processed_pages": 0,
            "failed_pages": 0,
            "total_movies": 0,
            "successful_movies": 0,
            "failed_movies": 0,
            "status": "idle",
            # "current_page": None,
            "start_time": None,
            "end_time": None,
            "errors": []
        }
    
    async def crawl_movies_api(self, max_pages: int = 5, start_page: int = 1) -> Dict[str, Any]:
        try:
            # Calculate actual total pages to process
            total_pages = max_pages - start_page + 1
            self._start_crawling(total_pages, start_page, max_pages)
            logger.info(f"Starting to crawl from page {start_page} to {max_pages} (total: {total_pages} pages)")
            
            async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
                for page in range(start_page, max_pages + 1):
                    success = await self._process_page(client, page)
                    self._update_processed_pages(success)
                    
                    # Delay between requests
                    if page < max_pages:
                        await asyncio.sleep(self.DELAY_BETWEEN_REQUESTS)
            
            self._complete_crawling()
            logger.info(f"Crawling completed. Pages: {self.status['processed_pages']}/{total_pages} (from page {start_page} to {max_pages})")
            
            return {
                "success": True,
                "summary": self.get_status()
            }
            
        except Exception as e:
            self._fail_crawling()
            logger.error(f"Crawling failed: {str(e)}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def _process_page(self, client: httpx.AsyncClient, page: int) -> bool:
        """Process a single page"""
        try:
            logger.info(f"Crawling page {page}")
            
            # Prepare request parameters
            params = self.DEFAULT_PARAMS.copy()
            params["page"] = page
            
            # Make API request
            response = await client.get(self.API_BASE_URL, params=params)
            response.raise_for_status()
            
            data = response.json()
            items = data["result"].get("items", [])
            logger.info(f"Found {len(items)} movies on page {page}")
            
            # Process each movie
            for item in items:
                await self._process_movie(item)
            
            return True
            
        except Exception as e:
            error_msg = f"Error crawling page {page}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return False
    
    async def _process_movie(self, item: Dict[str, Any]):
        """Process a single movie"""
        try:
            # Transform data to VodCreate schema
            vod_create = self._transform_to_vod(item)
            
            # Save to database
            await crud_vod.create_vod(vod_create)
            
            logger.info(f"Successfully saved movie: {vod_create.title}")
            self._update_movie_progress(success=True)
            
        except Exception as e:
            error_msg = f"Error processing movie {item.get('_id', 'unknown')}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            self._update_movie_progress(success=False, error_msg=error_msg)
    
    def _transform_to_vod(self, item: Dict[str, Any]) -> VodCreate:
        """Transform API item to VodCreate schema"""
        try:
            # Extract info
            movie_id = item.get('_id',"")
            title = item.get("title", "Unknown Title")
            description = self._clean_description(item.get("overview", ""))
            release_year = self._extract_release_year(item)
            duration = item.get("runtime")
            
            # Convert age_rating to string
            age_rating_raw = item.get("rating", "")
            age_rating = str(age_rating_raw) if age_rating_raw is not None else ""
            
            # Convert video_quality to string   
            video_quality_raw = item.get("quality", "")
            video_quality = str(video_quality_raw) if video_quality_raw is not None else ""
            
            # Extract complex fields
            rating = self._extract_rating(item)
            genres = self._extract_genres(item)
            country = self._extract_country(item)
            thumbnail_url = self._extract_thumbnail_url(item)
            url = self._create_movie_url(item)

            return VodCreate(
                movie_id=movie_id,
                url=url,
                title=title,
                description=description,
                rating=rating,
                # view_count=None,
                release_year=release_year,
                duration=duration,
                genre=genres,
                country=country,
                thumbnail_url=thumbnail_url,
                # video_url=None,
                video_quality=video_quality,
                # actors=None,
                # director=None,
                age_rating=age_rating,
                # access_type="Free"
            )
        except Exception as e:
            logger.error(f"Failed to transform movie data: {str(e)}", exc_info=True)
            raise 

    def _extract_rating(self, item: Dict[str, Any]) -> Optional[float]:
        """Extract and convert IMDB rating"""
        imdb_rating = item.get("imdb_rating")
        if not imdb_rating:
            return None
            
        if isinstance(imdb_rating, dict) and "$numberDecimal" in imdb_rating:
            decimal_value = imdb_rating["$numberDecimal"]
            return float(decimal_value) if decimal_value != "0" else None
        elif isinstance(imdb_rating, str):
            try:
                return float(imdb_rating)
            except ValueError:
                return None
        return None
    
    def _extract_genres(self, item: Dict[str, Any]) -> list:
        """Extract genres list"""
        genres = item.get("genres", [])
        return [g["name"] for g in genres if g.get("name")]
    
    def _extract_country(self, item: Dict[str, Any]) -> Optional[str]:
        """Extract country from origin_country array"""
        origin_countries = item.get("origin_country", [])
        return origin_countries[0] if origin_countries else None
    
    def _extract_thumbnail_url(self, item: Dict[str, Any]) -> Optional[str]:
        """Extract thumbnail URL - only filename"""
        images = item.get("images", {})
        posters = images.get("posters", [])
        if posters:
            path = posters[0].get("path", "")
            if path:
                # Extract only the filename from the path
                filename = path.split("/")[-1]
                return filename
        return None
    
    def _create_movie_url(self, item: Dict[str, Any]) -> str:
        """Create movie URL from slug and ID"""
        slug = item.get("slug", "")
        movie_id = item.get("_id", "")
        return f"{self.MOVIE_BASE_URL}{slug}.{movie_id}"
    
    def _clean_description(self, description: str) -> str:
        """Clean description text"""
        if not description:
            return ""
        # Remove \r\n and normalize whitespace
        description = re.sub(r'[\r\n]+', ' ', description).strip()
        return re.sub(r'\s+', ' ', description)
    
    def _extract_release_year(self, item: Dict[str, Any]) -> Optional[int]:
        """Extract and convert release year"""
        year = item.get("year")
        return int(year) if year and year.isdigit() else None
    
        
    # Metrics tracking methods
    def _start_crawling(self, total_pages: int, start_page: int = 1, end_page: int = None):
        """Start crawling session"""
        self.status.update({
            "status": "running",
            "start_time": datetime.now().isoformat(),
            "total_pages": total_pages,
            "start_page": start_page,
            "end_page": end_page or (start_page + total_pages - 1),
            "current_page": start_page,
            "processed_pages": 0,
            "failed_pages": 0,
            "total_movies": 0,
            "successful_movies": 0,
            "failed_movies": 0,
            "errors": [] })
        
    def _complete_crawling(self):
        """Complete crawling session"""
        self.status.update({
            "status": "completed",
            "end_time": datetime.now().isoformat(),
            # "current_page": None
            # "processed_pages": None
        })
    
    def _fail_crawling(self):
        """Mark crawling as failed"""
        self.status.update({
            "status": "failed",
            "end_time": datetime.now().isoformat(),
            # "current_page": None
            # "processed_pages": None
        })
    
    def _update_processed_pages(self, success: bool = True):
        """Update page processing progress"""
        if success:
            self.status["processed_pages"] += 1
        else:
            self.status["failed_pages"] += 1
    
    def _update_movie_progress(self, success: bool = True, error_msg: str = None):
        """Update movie processing progress"""
        self.status["total_movies"] += 1
        if success:
            self.status["successful_movies"] += 1
        else:
            self.status["failed_movies"] += 1
            if error_msg:
                self.status["errors"].append(error_msg)
