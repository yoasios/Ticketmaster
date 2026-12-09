import json
import logging

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.auth.auth import cookie_name, secret_key
from backend.notifications import manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket):
    """
    Authenticated notification stream. The JWT is read from the auth cookie,
    which browsers send automatically on the same-origin WebSocket handshake.
    """
    token = websocket.cookies.get(cookie_name)
    user_id = None
    if token:
        try:
            payload = jwt.decode(token, secret_key, algorithms=["HS256"])
            user_id = payload.get("user_id")
        except jwt.PyJWTError:
            user_id = None

    if not user_id:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    manager.connect(user_id, websocket)
    try:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"Notifications WS error for user {user_id}: {e}")
    finally:
        manager.disconnect(user_id, websocket)
