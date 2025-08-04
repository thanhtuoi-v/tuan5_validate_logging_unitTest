from typing import List, Optional, Generic, TypeVar
from pydantic import BaseModel, Field, ConfigDict, BeforeValidator, model_serializer
from typing_extensions import Annotated
from app.utils.data_utils import objectid_str

ObjectIdStr = Annotated[str, BeforeValidator(objectid_str)]

class VodBase(BaseModel):
    movie_id: str
    title: str = Field(None, min_length=3, max_length=100)
    description: Optional[str] = None
    country: Optional[str] = None
    tags: Optional[List[str]] = None
    release_year: Optional[int] = None
    duration: Optional[int] = Field(None, ge=0)
    genre: Optional[List[str]] = Field(default_factory=list)
    access_type: Optional[str] = 'free'
    age_rating: Optional[str] = None
    thumbnail_url: Optional[str] = None
    video_url: Optional[str] = None
    video_quality: Optional[str] = None
    view_count: Optional[int] = Field(default=0, ge=0)
    rating: Optional[float] = Field(default=None, ge=0, le=10)
    actors: Optional[List[str]] = None
    director: Optional[str] = None
    episode_number: Optional[int] = Field(None, ge=1)
    url: Optional[str] = Field(None, pattern=r"^https?://")

class VodCreate(VodBase):
    pass

class VodUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    thumbnail_url: Optional[str] = None
    video_quality: Optional[str] = None
    director: Optional[str] = None
    actors: Optional[List[str]] = None
    
    
class VodResponse(VodBase):
   id: ObjectIdStr = Field(..., alias="_id")
   model_config = ConfigDict(populate_by_name=True)

   @model_serializer(mode="plain")
   def custom_serialize(self):
        data = self.__dict__.copy()
        id_value = data.pop("id", None)
        return {"_id": id_value, **data}

class VodListResponse(BaseModel):
    """Response model cho list view"""
    movie_id: str
    title: str
    genre: Optional[List[str]] = Field(default_factory=list)
    age_rating: Optional[str] = None
    release_year: Optional[int] = None
    duration: Optional[int] = None
    



# Schema cho pagination response
T = TypeVar('T')

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    limit: int
    total_pages: int
    
    @classmethod
    def create(cls, items: List[T], total: int, page: int, limit: int):
        total_pages = (total + limit - 1) // limit  # Ceiling division
        return cls(
            items=items,
            total=total,
            page=page, 
            limit=limit,
            total_pages=total_pages
        )



    