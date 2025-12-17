from fastapi import WebSocket
import json


class ConnectionManager:
    def __init__(self):
        self.active_connetcion: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connetcion.append(websocket)

    async def handle(self, data, websocket: WebSocket):
        if data == "spec":
            await websocket.send_text("SPEC OK!")
        elif data == "close":
            await self.disconnect(websocket)
        else:
            await websocket.send_text(data * 10)

    async def disconnect(self, websocket: WebSocket):
        await websocket.close()
        self.active_connetcion.remove(websocket)

    async def broadcast(self, data: str):
        for ws in self.active_connetcion:
            await ws.send_text(data)

    async def broadcast_json(self, data: dict):
        json_str = json.dumps(data, ensure_ascii=False)
        await self.broadcast(json_str)


manager = ConnectionManager()
