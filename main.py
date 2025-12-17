from fastapi import FastAPI, WebSocketDisconnect
from app.db.session import engine
from app.models.product import SQLModel
from app.nats.manager import nats_manager
from app.ws.manager import manager
from app.middleware import setup_middleware
from fastapi import WebSocket
from app.api.endpoints import router

app = FastAPI(
    title="Citilink API",
    version="1.0"
)


@app.on_event("startup")
async def on_startup():
    async with engine.begin() as conn:
        await conn.run_sync(
            SQLModel.metadata.create_all
        )
    await nats_manager.connect()


setup_middleware(app)
app.include_router(router)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            await manager.handle(data, websocket)
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
