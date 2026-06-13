import asyncio
import json
from typing import Any
from fastapi import WebSocket
from app.core.logging import get_logger

logger = get_logger(__name__)


class WebSocketManager:
    def __init__(self):
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)
        logger.info(f"WebSocket connected: {id(ws)} ({len(self._clients)} total)")

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self._clients.discard(ws)
        logger.info(f"WebSocket disconnected: {id(ws)} ({len(self._clients)} total)")

    async def broadcast(self, event: str, data: Any):
        payload = json.dumps({"event": event, "data": data}, default=str)
        async with self._lock:
            dead = set()
            for ws in self._clients:
                try:
                    await ws.send_text(payload)
                except Exception:
                    dead.add(ws)
            self._clients -= dead
            if dead:
                logger.debug(f"Removed {len(dead)} stale WebSocket connections")

    async def broadcast_candle(self, candle: dict):
        await self.broadcast("candle_update", candle)

    async def broadcast_prediction(self, prediction: dict):
        await self.broadcast("prediction_update", prediction)

    async def broadcast_trajectories(self, trajectories: list[dict]):
        await self.broadcast("trajectory_update", {"trajectories": trajectories})

    async def broadcast_metrics(self, metrics: dict):
        await self.broadcast("metrics_update", metrics)

    async def broadcast_replay(self, replay_data: dict):
        await self.broadcast("replay_update", replay_data)

    @property
    def client_count(self) -> int:
        return len(self._clients)


ws_manager = WebSocketManager()
