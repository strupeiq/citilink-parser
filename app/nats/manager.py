import json
import nats
from nats.aio.client import Client as NATSClient
from app.schemas.product import ProductEvent
from app.ws.manager import manager


class NatsManager:
    def __init__(self):
        self.nc: NATSClient | None = None

    async def connect(self):
        try:
            self.nc = await nats.connect("nats://localhost:4222")
            print("Подключение к NATS установлено")
            await self.nc.subscribe("product_events", cb=self.handle_nats_message)

        except Exception as e:
            print(f"Ошибка подключения к NATS: {e}")
            self.nc = None

    async def publish_product_event(self, event: ProductEvent):
        if self.nc:
            try:
                event_data = json.dumps(event.dict(), ensure_ascii=False)
                await self.nc.publish("product_events", event_data.encode())
                print(f"Событие отправлено в NATS: {event.event_type} product {event.product_id}")
            except Exception as e:
                print(f"Ошибка отправки в NATS: {e}")

    async def handle_nats_message(self, msg):
        try:
            data = msg.data.decode()
            await manager.broadcast(data)
        except Exception as e:
            print(f"Ошибка обработки сообщения NATS: {e}")


nats_manager = NatsManager()


async def send_product_event(event_type: str, task):
    from app.services.product_service import send_product_event as _send_product_event
    await _send_product_event(event_type, task)
