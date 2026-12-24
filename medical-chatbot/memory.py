import json

import redis

import config


class ChatMemory:
    def __init__(self):
        self.local = {}
        try:
            self.client = redis.Redis.from_url(
                config.REDIS_URL, decode_responses=True, socket_connect_timeout=2
            )
            self.client.ping()
        except (redis.RedisError, ValueError):
            self.client = None

    @property
    def persistent(self):
        return self.client is not None

    def add(self, session_id, message):
        if not self.client:
            self.local.setdefault(session_id, []).append(message)
            return
        key = f"chat:{session_id}"
        pipe = self.client.pipeline()
        pipe.rpush(key, json.dumps(message))
        pipe.expire(key, config.HISTORY_TTL)
        pipe.execute()

    def get(self, session_id):
        if not self.client:
            return list(self.local.get(session_id, []))
        return [json.loads(item) for item in self.client.lrange(f"chat:{session_id}", 0, -1)]

    def clear(self, session_id):
        if not self.client:
            self.local.pop(session_id, None)
            return
        self.client.delete(f"chat:{session_id}")
