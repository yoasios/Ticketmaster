"""
Real-time notification system backed by Redis pub/sub.

Architecture (load-balancer safe):
- Any app instance can publish a notification via notify_user().
- The message is published to a Redis channel "notify:user:{user_id}".
- EVERY instance runs a background pub/sub listener that fans the message
  out to the WebSocket connections it holds locally for that user.
- This means a user connected to instance A still receives notifications
  published by instance B, with no sticky sessions required.
- If Redis is unavailable, notify_user() falls back to delivering directly
  to connections on the local instance only.
"""

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone

import redis.asyncio as aioredis
from fastapi import WebSocket

from backend.redis.redis_client import cache

logger = logging.getLogger(__name__)

CHANNEL_PREFIX = "notify:user:"
MAX_CONNECTIONS_PER_USER = 10


class NotificationManager:
    def __init__(self):
        # user_id -> set of locally-held WebSockets
        self._connections = defaultdict(set)
        self._redis = None
        self._pubsub = None
        self._listener_task = None
        self._loop = None

    async def start(self):
        """Start the Redis pub/sub listener. Call once on app startup."""
        self._loop = asyncio.get_running_loop()
        if not cache.enabled:
            logger.warning("Notifications: Redis unavailable - local delivery only")
            return
        try:
            self._redis = aioredis.Redis(
                host="localhost", port=6379, decode_responses=True,
                socket_connect_timeout=2, socket_timeout=2,
            )
            self._pubsub = self._redis.pubsub()
            await self._pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
            self._listener_task = asyncio.create_task(self._listen())
            logger.info("Notifications: Redis pub/sub listener started")
        except Exception as e:
            logger.warning(f"Notifications: pub/sub unavailable ({e}) - local delivery only")
            self._redis = None
            self._pubsub = None

    async def stop(self):
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        if self._pubsub:
            try:
                await self._pubsub.punsubscribe()
                await self._pubsub.aclose()
            except Exception:
                pass
        if self._redis:
            try:
                await self._redis.aclose()
            except Exception:
                pass
        self._connections.clear()

    async def _listen(self):
        """Fan messages from Redis out to local WebSocket connections."""
        try:
            async for message in self._pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                channel = message.get("channel", "")
                try:
                    user_id = int(channel[len(CHANNEL_PREFIX):])
                except (ValueError, IndexError):
                    continue
                await self._deliver_local(user_id, message.get("data"))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Notifications: pub/sub listener failed: {e}")

    def connect(self, user_id: int, websocket: WebSocket):
        conns = self._connections[user_id]
        if len(conns) >= MAX_CONNECTIONS_PER_USER:
            # Drop the oldest connection to bound resource usage
            try:
                conns.pop()
            except KeyError:
                pass
        conns.add(websocket)
        logger.info(f"Notifications: user {user_id} connected ({len(conns)} sockets)")

    def disconnect(self, user_id: int, websocket: WebSocket):
        conns = self._connections.get(user_id)
        if not conns:
            return
        conns.discard(websocket)
        if not conns:
            self._connections.pop(user_id, None)
        logger.info(f"Notifications: user {user_id} disconnected")

    async def _deliver_local(self, user_id: int, raw_payload):
        conns = list(self._connections.get(user_id, ()))
        for ws in conns:
            try:
                await ws.send_text(raw_payload if isinstance(raw_payload, str) else json.dumps(raw_payload))
            except Exception:
                self.disconnect(user_id, ws)
                try:
                    await ws.close()
                except Exception:
                    pass

    async def publish_local(self, user_id: int, payload: dict):
        """Deliver directly to local connections (Redis-down fallback)."""
        await self._deliver_local(user_id, json.dumps(payload))


manager = NotificationManager()


def notify_user(user_id: int, ntype: str, title: str, body: str = "",
                link: str = None, data: dict = None):
    """
    Send a real-time notification to a user.

    Safe to call from sync route handlers. Publishes to Redis pub/sub so every
    app instance behind a load balancer can deliver it; falls back to local
    WebSocket delivery when Redis is unavailable.
    """
    if not user_id:
        return
    payload = {
        "type": ntype,
        "title": title,
        "body": body,
        "link": link,
        "data": data or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    raw = json.dumps(payload)

    if cache.enabled:
        try:
            cache.redis.publish(f"{CHANNEL_PREFIX}{user_id}", raw)
            return
        except Exception as e:
            logger.warning(f"Notifications: Redis publish failed for user {user_id}: {e}")

    # Fallback: deliver to connections on this instance only
    loop = manager._loop
    if loop and loop.is_running():
        try:
            asyncio.run_coroutine_threadsafe(manager.publish_local(user_id, payload), loop)
        except Exception as e:
            logger.warning(f"Notifications: local delivery failed for user {user_id}: {e}")
