from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
import os
import asyncpg
import motor.motor_asyncio
import redis.asyncio as aioredis

app = FastAPI(
    title="URL Shortner",
    version="1.0.0",
)

# Environment variables
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_DB = os.getenv("POSTGRES_DB", "urlshortener")
POSTGRES_USER = os.getenv("POSTGRES_USER", "urluser")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "urlpass")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

# DB clients (initialized in startup event)
pg_pool = None
mongo_client = None
redis_client = None

class URLRequest(BaseModel):
    long_url: HttpUrl

@app.on_event("startup")
async def startup():
    global pg_pool, mongo_client, redis_client
    pg_pool = await asyncpg.create_pool(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD
    )
    mongo_client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
    redis_client = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

@app.on_event("shutdown")
async def shutdown():
    global pg_pool, mongo_client, redis_client
    await pg_pool.close()
    mongo_client.close()
    await redis_client.close()

@app.post("/api/urls", status_code=201)
async def create_short_url(req: URLRequest):
    # 1. Get an unused key from PostgreSQL
    async with pg_pool.acquire() as conn:
        row = await conn.fetchrow("UPDATE short_keys SET used=TRUE WHERE used=FALSE RETURNING short_url_id;")
        if not row:
            raise HTTPException(status_code=500, detail="No available short URLs. Please try again later.")
        short_url_id = row["short_url_id"]
    # 2. Store mapping in MongoDB
    url_doc = {
        "short_url_id": short_url_id,
        "long_url": req.long_url,
        # Add user_id, created_at, metadata as needed
    }
    await mongo_client.urlshort.urls.insert_one(url_doc)
    # 3. Optionally cache in Redis
    await redis_client.set(short_url_id, req.long_url, ex=86400)  # 24h TTL
    return {"short_url": f"http://short.ly/{short_url_id}"}

@app.get("/api/urls/{short_url_id}")
async def redirect_short_url(short_url_id: str, request: Request):
    # 1. Try Redis cache
    long_url = await redis_client.get(short_url_id)
    if not long_url:
        # 2. Fallback to MongoDB
        doc = await mongo_client.urlshort.urls.find_one({"short_url_id": short_url_id})
        if not doc:
            raise HTTPException(status_code=404, detail="Short URL not found.")
        long_url = doc["long_url"]
        # 3. Cache in Redis
        await redis_client.set(short_url_id, long_url, ex=86400)
    # 4. Redirect
    return RedirectResponse(long_url, status_code=301)
