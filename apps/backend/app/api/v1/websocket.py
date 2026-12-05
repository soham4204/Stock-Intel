import asyncio
import json
from datetime import datetime
from typing import List, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.core.logging import logger

router = APIRouter(tags=["WebSockets"])

class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"[WS] Client connected. Active clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"[WS] Client disconnected. Active clients: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_text(json.dumps(message))
            except Exception:
                self.disconnect(connection)

manager = ConnectionManager()

@router.websocket("/ws/market")
async def websocket_market_feed(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send initial connection handshake
        await websocket.send_text(json.dumps({
            "event": "market_status",
            "status": "CONNECTED",
            "market": "NSE_EQUITY",
            "timestamp": datetime.utcnow().isoformat()
        }))

        # Maintain heartbeat and listen for client subscriptions
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=20.0)
                # Client message handling (e.g. subscribe to symbol)
                req = json.loads(data)
                if req.get("action") == "ping":
                    await websocket.send_text(json.dumps({"event": "pong", "timestamp": datetime.utcnow().isoformat()}))
            except asyncio.TimeoutError:
                # Send periodic heartbeat
                await websocket.send_text(json.dumps({
                    "event": "heartbeat",
                    "timestamp": datetime.utcnow().isoformat()
                }))
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"[WS] Feed error: {e}")
        manager.disconnect(websocket)

