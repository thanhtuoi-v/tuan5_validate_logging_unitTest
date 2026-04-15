# VOD Service API

This backend service is built with FastAPI to crawl, store, and serve VOD (Video on Demand) movie data.
The system uses MongoDB for data storage, Redis for caching, and MongoDB Change Streams to update the latest movies cache in real time.

## Key Features

- CRUD operations for VOD movies via REST API
- Movie listing with pagination, search, sorting, and Redis caching
- Background crawling of movie data from `rophim.me`
- MongoDB Change Stream to monitor new inserts and update `movies:latest` in Redis.
- MongoDB index management via admin endpoints

## Technologies Used

- FastAPI + Uvicorn
- MongoDB (Motor / PyMongo)
- Redis (redis-py asyncio)
- Pydantic v2 + pydantic-settings
- Pytest + pytest-asyncio

## Requirements

- Python 3.11+
- MongoDB (local or cloud, e.g., MongoDB Atlas)
- Redis 7+

## Installation & Local Setup

1. Clone source code.
2. Create a virtual environment and install dependencies:

```bash
python -m venv env
env\Scripts\activate
pip install -r requirements.txt
```

3. Create a `.env` file in the project root:

```env
MONGO_URL=<your_mongodb_connection_string>
REDIS_URL=redis://localhost:6379
LOG_LEVEL=INFO
```

4. Running API:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

5. Access docs:

- Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
- ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

## Run with Docker Compose

The project includes `docker-compose.yml` and `dockerfile`.

```bash
docker compose up --build
```

Default exposed sevices:

- API: `http://localhost:8000`
- Redis: `localhost:6379`

## Main Endpoints

All endpoints are prefixed with `/api/v1`.

### VOD

- `GET /vods`: Get movie list (supports `search`, `page`, `limit`, `sort_by`).
- `GET /vods/{vod_id}`: Get movie details
- `POST /vods`: Create a new movie
- `PUT /vods/{vod_id}`: Update a movie
- `DELETE /vods/{vod_id}`: Delete a movie
- `GET /vods/latest`: Get latest movies from Redis cache

### Crawler

- `POST /crawler/start`: Start crawling movie data (background task).
- `GET /crawler/status`: Check crawling status
- `GET /crawler/stats`: Get overall movie statistics

### Change Stream

- `POST /change_stream/start`: Start Change Stream listener
- `POST /change_stream/stop`: Stop Change Stream
- `GET /change_stream/status`: Get current status

### Admin Index

- `POST /admin/indexes`: Create indexes for `vods` collection
- `GET /admin/indexes`: List current indexes

## Cache & Change Stream

- VOD list data is cached using keys that include query parameters (`search`, `page`, `limit`, `sort_by`).
- The `movies:latest` key stores the latest movies.
- When a new record is inserted into MongoDB, the Change Stream will:
  - Capture the insert event
  - Normalize data to the `VodResponse` schema
  - Push the new movie to the top of the `movies:latest` list in Redis

## Running Test

```bash
pytest -q
```

Run a specific test file:

```bash
pytest app/tests/integration/test_vod_api_response.py -q
```

