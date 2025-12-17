import time
from app.nats.manager import nats_manager
from app.models.product import ProductModel
from app.schemas.product import ProductEvent


async def send_product_event(event_type: str,
                             product: ProductModel,
                             extra_data: dict = None):
    event = ProductEvent(
        event_type=event_type,
        product_id=product.id,
        product_title=product.title,
        timestamp=time.time(),
        extra_data=extra_data
    )
    await nats_manager.publish_product_event(event)
