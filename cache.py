
import os
import json
import redis
import logging

from redis.exceptions import RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL")

redis_client = (
    redis.Redis.from_url(
        REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry=Retry(NoBackoff(), 0)
    )
    if REDIS_URL else None
)


def get_cache(key):
    if redis_client is None:
        return None

    try:
        value = redis_client.get(key)
        return json.loads(value) if value else None

    except (RedisError, ValueError):
        logger.warning("Cache unavailable, using database")
        return None


def set_cache(key, value, ttl=60):
    if redis_client is None:
        return

    try:
        redis_client.setex(
            key,
            ttl,
            json.dumps(value)
        )

    except RedisError:
        logger.warning("Cache write skipped")
