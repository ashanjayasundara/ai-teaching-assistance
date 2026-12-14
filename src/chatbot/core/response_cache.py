import hashlib
import json

import redis

from chatbot.core.config import settings

class ResponseCache:

    def __init__(self):
        self.redis = redis.Redis(
            host=settings.REDIS_CACHE_HOST,
            port=settings.REDIS_CACHE_PORT,
            db=settings.REDIS_CACHE_DB_INDEX,
            decode_responses=True,
        )

    def generate_key(
        self,
        question: str,
        user_id: str,
        collection: str,
    ) -> str:

        normalized_question = " ".join(question.lower().split())

        raw_key = (
            f"{user_id}:"
            f"{collection}:"
            f"{normalized_question}"
        )

        return "rag:response:" + hashlib.sha256(
            raw_key.encode()
        ).hexdigest()

    def get(self, key: str):

        cached = self.redis.get(key)

        if cached:
            return json.loads(cached)

        return None

    def set(self, key: str, response: str, ttl: int = 3600):

        self.redis.set(
            key,
            json.dumps(response),
            ex=ttl,
        )