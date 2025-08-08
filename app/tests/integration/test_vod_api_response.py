import pytest
from unittest.mock import patch
from fastapi import HTTPException
from bson import ObjectId
from app.schemas.vod import VodCreate, VodResponse, VodUpdate


pytestmark = pytest.mark.asyncio


class TestVodAPIResponse:
    """Test suite for VOD API endpoint input/output responses"""

    @pytest.fixture
    def mock_vod_data(self):
        """Sample VOD data for testing"""
        return {
            "_id": ObjectId(),
            "movie_id": "test_movie_001",
            "title": "Test Movie",
            "description": "A test movie description",
            "url": "https://example.com/movie",
            "tags": ["action", "drama"],
            "release_year": 2023,
            "duration": 120,
            "genre": ["Action", "Drama"],
            "thumbnail_url": "https://example.com/thumb.jpg",
            "video_quality": "HD",
            "view_count": 1000,
            "rating": 8.5,
            "episode_number": None,
        }

    @pytest.fixture
    def vod_create_payload(self):
        """Valid VodCreate payload for testing"""
        return {
            "movie_id": "new_movie_001",
            "title": "New Movie",
            "description": "A new movie",
            "url": "https://example.com/new-movie",
            "tags": ["comedy"],
            "release_year": 2024,
            "duration": 90,
            "genre": ["Comedy"],
            "thumbnail_url": "https://example.com/new-thumb.jpg",
            "video_quality": "4K",
            "view_count": 0,
            "rating": 7.0,
        }

    @pytest.fixture
    def vod_update_payload(self):
        """Valid VodUpdate payload for testing"""
        return {
            "title": "Updated Movie Title",
            "description": "Updated description",
            "rating": 9.0,
            "view_count": 5000
        }

    # Test GET /vods - List all VODs
    @patch('app.crud.vod.list_vods')
    @patch('app.crud.vod.count_vods')
    @patch('app.utils.cache.get_or_set_cache')
    @pytest.mark.asyncio
    async def test_read_vods_success_response(self, mock_cache, mock_count_vods, mock_list_vods, mock_vod_data):
        """Test successful response for GET /vods"""
        # Arrange
        expected_vods = [
            VodResponse(**mock_vod_data),
            VodResponse(**{**mock_vod_data, "_id": ObjectId(), "title": "Another Movie"})
        ]
        
        mock_list_vods.return_value = expected_vods
        mock_count_vods.return_value = 2
        
        # Mock cache để call through to actual functions
        async def mock_cache_side_effect(key, fetch_fn, ttl):
            return await fetch_fn()
        
        mock_cache.side_effect = mock_cache_side_effect
        
        # Act - Call with proper Query parameters
        from app.api.v1.endpoints.vod import read_vods
        result = await read_vods(search=None, page=1, limit=10, sort_by="release_year")

        # Assert
        assert hasattr(result, 'items')
        assert hasattr(result, 'total')
        assert len(result.items) == 2
        assert result.total == 2
        assert result.page == 1
        assert result.limit == 10

    @patch('app.crud.vod.list_vods')
    @patch('app.crud.vod.count_vods')
    @patch('app.utils.cache.get_or_set_cache')
    @pytest.mark.asyncio
    async def test_read_vods_empty_response(self, mock_cache, mock_count_vods, mock_list_vods):
        """Test empty response for GET /vods"""
        # Arrange
        mock_list_vods.return_value = []  # Empty movies list
        mock_count_vods.return_value = 0  # Zero count
        
        # Mock cache để call through to actual functions
        async def mock_cache_side_effect(key, fetch_fn, ttl):
            return await fetch_fn()
        
        mock_cache.side_effect = mock_cache_side_effect

        # Act
        from app.api.v1.endpoints.vod import read_vods
        result = await read_vods(search=None, page=1, limit=10, sort_by="release_year")

        # Assert
        assert hasattr(result, 'items')
        assert hasattr(result, 'total')
        assert len(result.items) == 0
        assert result.total == 0

    # Test GET /vods/{vod_id} - Get single VOD
    @patch('app.services.detail_enricher.CrawlerDetailMovie.crawl_movie_details')
    @pytest.mark.asyncio
    async def test_read_doc_success_response(self, mock_crawl_details, mock_vod_data):
        """Test successful response for GET /vods/{vod_id}"""
        # Arrange
        vod_id = str(mock_vod_data["_id"])
        expected_vod = VodResponse(**mock_vod_data)
        mock_crawl_details.return_value = expected_vod

        # Act
        from app.api.v1.endpoints.vod import read_doc
        result = await read_doc(vod_id)

        # Assert
        assert isinstance(result, VodResponse)
        assert result.id == vod_id
        assert result.title == "Test Movie"
        assert result.rating == 8.5
        mock_crawl_details.assert_called_once_with(vod_id)

    @patch('app.services.detail_enricher.CrawlerDetailMovie.crawl_movie_details')
    @pytest.mark.asyncio
    async def test_read_doc_not_found_response(self, mock_crawl_details):
        """Test 404 response for GET /vods/{vod_id} when VOD not found"""
        # Arrange
        vod_id = str(ObjectId())
        mock_crawl_details.return_value = None

        # Act & Assert
        from app.api.v1.endpoints.vod import read_doc
        with pytest.raises(HTTPException) as exc_info:
            await read_doc(vod_id)

        assert exc_info.value.status_code == 404
        assert exc_info.value.detail == "VOD not found"

    # Test POST /vods - Create VOD
    @patch('app.crud.vod.create_vod')
    @pytest.mark.asyncio
    async def test_create_vod_success_response(self, mock_create_vod, vod_create_payload, mock_vod_data):
        """Test successful response for POST /vods"""
        # Arrange
        create_input = VodCreate(**vod_create_payload)
        expected_response = VodResponse(**{**mock_vod_data, **vod_create_payload})
        mock_create_vod.return_value = expected_response

        # Act
        from app.api.v1.endpoints.vod import create_vod
        result = await create_vod(create_input)

        # Assert
        assert isinstance(result, VodResponse)
        assert result.title == "New Movie"
        assert result.url == "https://example.com/new-movie"
        assert result.rating == 7.0
        assert hasattr(result, 'id')
        mock_create_vod.assert_called_once_with(create_input)

    @pytest.mark.parametrize("invalid_payload,expected_error", [
        ({"title": "A", "url": "https://example.com"}, "title"),  # Title too short
        ({"title": "Valid Title", "url": "ftp://invalid"}, "url"),  # Invalid URL pattern
        ({"title": "Valid Title", "url": "https://example.com", "duration": -5}, "duration"),  # Negative duration
        ({"title": "Valid Title", "url": "https://example.com", "rating": 15}, "rating"),  # Rating > 10
    ])
    def test_create_vod_validation_errors(self, invalid_payload, expected_error):
        """Test validation errors for POST /vods with invalid input"""
        # Act & Assert
        with pytest.raises(ValueError):  # Pydantic validation error
            VodCreate(**invalid_payload)

    # Test PUT /vods/{vod_id} - Update VOD
    @patch('app.crud.vod.update_vod')
    @pytest.mark.asyncio
    async def test_update_vod_success_response(self, mock_update_vod, vod_update_payload, mock_vod_data):
        """Test successful response for PUT /vods/{vod_id}"""
        # Arrange
        vod_id = str(mock_vod_data["_id"])
        update_input = VodUpdate(**vod_update_payload)
        updated_data = {**mock_vod_data, **vod_update_payload}
        expected_response = VodResponse(**updated_data)
        mock_update_vod.return_value = expected_response

        # Act
        from app.api.v1.endpoints.vod import update_vod
        result = await update_vod(vod_id, update_input)

        # Assert
        assert isinstance(result, VodResponse)
        assert result.title == "Updated Movie Title"
        assert result.description == "Updated description"
        assert result.rating == 9.0
        assert result.view_count == 5000
        mock_update_vod.assert_called_once_with(vod_id, update_input)

    @patch('app.crud.vod.update_vod')
    @pytest.mark.asyncio
    async def test_update_vod_not_found_response(self, mock_update_vod, vod_update_payload):
        """Test 404 response for PUT /vods/{vod_id} when VOD not found"""
        # Arrange
        vod_id = str(ObjectId())
        update_input = VodUpdate(**vod_update_payload)
        mock_update_vod.return_value = None

        # Act & Assert
        from app.api.v1.endpoints.vod import update_vod
        with pytest.raises(HTTPException) as exc_info:
            await update_vod(vod_id, update_input)

        assert exc_info.value.status_code == 404
        assert exc_info.value.detail == "VOD not found"

    # Test DELETE /vods/{vod_id} - Delete VOD
    @patch('app.crud.vod.delete_vod')
    @pytest.mark.asyncio
    async def test_delete_vod_success_response(self, mock_delete_vod):
        """Test successful response for DELETE /vods/{vod_id}"""
        # Arrange
        vod_id = str(ObjectId())
        mock_delete_vod.return_value = True

        # Act
        from app.api.v1.endpoints.vod import delete_vod
        result = await delete_vod(vod_id)

        # Assert
        assert result is None  # DELETE returns nothing on success
        mock_delete_vod.assert_called_once_with(vod_id)

    @patch('app.crud.vod.delete_vod')
    @pytest.mark.asyncio
    async def test_delete_vod_not_found_response(self, mock_delete_vod):
        """Test 404 response for DELETE /vods/{vod_id} when VOD not found"""
        # Arrange
        vod_id = str(ObjectId())
        mock_delete_vod.return_value = False

        # Act & Assert
        from app.api.v1.endpoints.vod import delete_vod
        with pytest.raises(HTTPException) as exc_info:
            await delete_vod(vod_id)

        assert exc_info.value.status_code == 404
        assert exc_info.value.detail == "VOD not found"

    # Test Response Format Validation
    def test_vod_response_format(self, mock_vod_data):
        """Test VodResponse format includes all required fields"""
        # Act
        response = VodResponse(**mock_vod_data)
        response_dict = response.model_dump(by_alias=True)

        # Assert
        required_fields = ["_id", "movie_id", "title"]
        for field in required_fields:
            assert field in response_dict

        optional_fields = ["description", "tags", "genre", "rating", "view_count"]
        for field in optional_fields:
            assert field in response_dict

        # Test ID format
        assert isinstance(response_dict["_id"], str)
        assert response.id == str(mock_vod_data["_id"])

    def test_vod_response_serialization_with_defaults(self):
        """Test VodResponse with minimal data uses default values"""
        # Arrange
        minimal_data = {
            "_id": ObjectId(),
            "movie_id": "FFFF",
            "title": "Minimal Movie",
            "url": "https://example.com/minimal"
        }

        # Act
        response = VodResponse(**minimal_data)
        response_dict = response.model_dump()

        # Assert
        assert response_dict["tags"] == None
        assert response_dict["genre"] == []
        assert response_dict["view_count"] == 0
        assert response_dict["rating"] is None
        assert response_dict["description"] is None
