import asyncio
from app.services.product_service import send_product_event
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession
from playwright.async_api import async_playwright
from app.models.product import ProductModel
from config import CHEK_INTERVAL


class PriceMonitor:
    BASE_URL = "https://www.citilink.ru"

    def __init__(self,
                 category_url:
                     str = "https://www.citilink.ru/catalog/planshety/"):
        self.category_url = category_url
        self.is_running = False
        self.task = None
        self.check_interval = CHEK_INTERVAL
        self.browser = None
        self.page = None

    async def start(self):
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(headless=True)
        context = await self.browser.new_context()
        self.page = await context.new_page()

    async def close(self):
        if self.browser:
            await self.browser.close()

    async def load_page(self, url):
        await self.page.goto(url)
        await self.page.wait_for_selector(
            '[data-meta-name="SnippetProductVerticalLayout"]',
            timeout=15_000
        )

    async def check_all_prices(self, db: AsyncSession, stop_flag_ref=None) -> None:
        print("Проверка цен запущена.")

        stmt = select(ProductModel)
        result = await db.execute(stmt)
        tablets = result.scalars().all()

        if not tablets:
            print("Нет товаров для проверки")
            return

        print(f"Всего товаров: {len(tablets)}")

        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context()
        changes_count = 0

        for i, tablet in enumerate(tablets):
            if stop_flag_ref and stop_flag_ref.get("should_stop"):
                if changes_count > 0:
                    await db.commit()
                print(f"Изменений в цене: {changes_count}")
                print("Получен сигнал остановки.")
                break
            print(f"\nПроверка: {tablet.title}")

            page = await context.new_page()
            await page.goto(tablet.url)

            try:
                await page.wait_for_selector(
                    '[data-meta-name="PriceBlock__price"]',
                    timeout=5000)
                price_element = await page.query_selector('[data-meta-price]')

                if price_element:
                    price_text = await price_element.text_content()
                    if price_text:
                        price_cleaned = ''.join(filter(str.isdigit, price_text))
                        if price_cleaned:
                            current_price = int(price_cleaned)

                            if current_price != tablet.price:
                                old_price = tablet.price
                                change_amount = current_price - old_price
                                if change_amount < 0:
                                    event_type = "depreciate"
                                    action = "упала"
                                if change_amount > 0:
                                    event_type = "rise"
                                    action = "поднялась"
                                tablet.price = current_price
                                extra_data = {
                                    "message": f"Цена товара '{tablet.title}' {action} на {abs(change_amount):,} руб.",
                                    "old_price": old_price,
                                    "new_price": current_price,
                                    "change_amount": change_amount,
                                    "action": action
                                }
                                changes_count += 1
                                await send_product_event(event_type,
                                                        tablet,
                                                        extra_data)
                            else:
                                print(f"  Цена без изменений: {current_price} руб.")

            except Exception as e:
                print(f"  Ошибка: {e}")

            await page.close()
            await asyncio.sleep(0.5)

        if changes_count > 0:
            await db.commit()
            print(f"Изменений в цене: {changes_count}")
        await browser.close()
        await playwright.stop()
        print("\nПроверка завершена!")
