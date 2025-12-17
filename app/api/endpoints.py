from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from app.models.product import ProductModel
from app.schemas.product import Product, ProductCreate, ProductUpdate, ProductEvent
from app.db.session import get_db, AsyncSession
from app.nats.manager import send_product_event
import asyncio
import time
from sqlalchemy import select
from app.nats.manager import nats_manager
from config import PAGES, CHEK_INTERVAL
from app.schemas.parser import CitilinkParser
from app.schemas.price_monitor import PriceMonitor


router = APIRouter()


@router.get("/products", response_model=list[Product])
async def get_products(db: AsyncSession = Depends(get_db)):
    stmt = select(ProductModel)
    result = await db.execute(stmt)
    products = result.scalars().all()
    return products


@router.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(ProductModel).where(ProductModel.id == product_id)
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )
    return product


@router.post("/products", response_model=Product, status_code=201)
async def create_product(product: ProductCreate,
                         db: AsyncSession = Depends(get_db)):
    new_product = ProductModel(
        title=product.title,
        price=product.price,
        url=product.url
    )
    db.add(new_product)
    await db.commit()
    await db.refresh(new_product)

    await send_product_event("created", new_product)

    return new_product


@router.patch("/products/{product_id}", response_model=Product)
async def update_product(product_id: int,
                         updated: ProductUpdate,
                         db: AsyncSession = Depends(get_db)):
    stmt = select(ProductModel).where(ProductModel.id == product_id)
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    product.title = updated.title
    product.price = updated.price
    product.url = updated.url
    await db.commit()
    await db.refresh(product)

    await send_product_event("updated", product)

    return product


@router.delete("/products/{product_id}", status_code=204)
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    obj = await db.get(ProductModel, product_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Product not found")

    product_data = {"id": obj.id, "title": obj.title}

    await db.delete(obj)
    await db.commit()

    event = ProductEvent(
        event_type="deleted",
        product_id=product_data["id"],
        product_title=product_data["title"],
        timestamp=time.time()
    )
    await nats_manager.publish_product_event(event)


@router.get("/parser")
async def parser(
    background_task: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):

    async def parse_single_page(url: str, db_session: AsyncSession):
        parser = CitilinkParser()
        try:
            await parser.start()
            await parser.load_page(url)
            await parser.parse_products(db_session)
            print(f"Страница {url} успешно обработана")
        finally:
            await parser.close()

    async def paginator_task(base_url: str,
                             max_pages: int,
                             db_session: AsyncSession):
        for page in range(1, max_pages + 1):
            new_url = f"{base_url}?p={page}"
            print(f"Обработка страницы {page}: {new_url}")
            await parse_single_page(new_url, db_session)
            await asyncio.sleep(2)

    category_url = "https://www.citilink.ru/catalog/planshety/"
    background_task.add_task(paginator_task, category_url, PAGES, db)

    return {"message": "Парсер запущен в фоне"}


periodic_task_running = False
periodic_task_event = asyncio.Event()


@router.post("/run-periodic", status_code=202)
async def run_periodic(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    global periodic_task_running, periodic_task_event

    if periodic_task_running:
        raise HTTPException(
            status_code=400,
            detail="Периодическая проверка уже запущена"
        )

    periodic_task_event.clear()
    periodic_task_running = True

    async def periodic_check():

        global periodic_task_running

        print(f"Запущена периодическая проверка цен (интервал: {CHEK_INTERVAL} секунд)")

        while periodic_task_running:
            try:
                print("НАЧАЛО ПРОВЕРКИ")

                monitor = PriceMonitor()
                await monitor.start()

                for page_num in range(1, PAGES + 1):

                    if not periodic_task_running:
                        break

                    url = f"{monitor.category_url}?p={page_num}"
                    await monitor.load_page(url)
                    await monitor.check_all_prices(db)
                    await asyncio.sleep(1)

                await monitor.close()

                if periodic_task_running:
                    print(f"Проверка завершена. Следующий запуск через {CHEK_INTERVAL} секунд...")

            except Exception as e:
                print(f"Ошибка при проверке: {e}")

            if periodic_task_running:
                try:
                    await asyncio.wait_for(
                        periodic_task_event.wait(),
                        timeout=CHEK_INTERVAL
                    )
                    break

                except asyncio.TimeoutError:
                    continue

        print("Периодическая проверка остановлена")
        periodic_task_running = False

    background_tasks.add_task(periodic_check)

    return {
        "message": "Периодическая проверка запущена",
        "interval_seconds": CHEK_INTERVAL,
        "stop_endpoint": "/products/stop-periodic"
    }


@router.post("/stop-periodic", status_code=200)
async def stop_periodic():
    global periodic_task_running, periodic_task_event

    if not periodic_task_running:
        raise HTTPException(
            status_code=400,
            detail="Периодическая проверка не запущена"
        )

    periodic_task_running = False
    periodic_task_event.set()

    return {
        "message": "Запрос на остановку периодической проверки отправлен",
        "status": "stopping",
        "note": "Остановка может занять несколько секунд"
    }


@router.post("/products/run", status_code=202)
async def run_background_task(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    async def check_task():
        monitor = PriceMonitor()
        try:
            await monitor.start()
            print("НАЧАЛО ПРОВЕРКИ")
            for page_num in range(1, PAGES + 1):
                url = f"{monitor.category_url}?p={page_num}"
                await monitor.load_page(url)
                await monitor.check_all_prices(db)
                await asyncio.sleep(1)
        finally:
            await monitor.close()

    background_tasks.add_task(check_task)
    return {"message": "Проверка цен в фоне запущена"}
