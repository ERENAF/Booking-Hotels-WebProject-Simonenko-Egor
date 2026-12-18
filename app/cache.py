import os
import json
import redis

CACHE_KEY = "rooms:stats"
CACHE_TTL = int(os.getenv("CACHE_TTL", "60"))

redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379/0"),
    decode_responses=True,
    socket_connect_timeout=1,
    socket_timeout=1
)


def get_cached_stats():
    try:
        data = redis_client.get(CACHE_KEY)
        if data is not None:
            return json.loads(data)
    except redis.exceptions.RedisError:
        pass

    return None


def set_cached_stats(data):
    try:
        redis_client.setex(
            CACHE_KEY,
            CACHE_TTL,
            json.dumps(data)
        )
    except redis.exceptions.RedisError:
        pass


def invalidate_stats():
    try:
        redis_client.delete(CACHE_KEY)
    except redis.exceptions.RedisError:
        pass
