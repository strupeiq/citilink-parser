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

    async def check_all_prices(self, db: AsyncSession) -> None:
        cards = await self.page.query_selector_all(
            '[data-meta-name="SnippetProductVerticalLayout"]',
        )

        saved_count = 0
        for card in cards:
            try:
                name_el = await card.query_selector(
                    '[data-meta-name="Snippet__title"]')
                if not name_el:
                    continue
                name = (await name_el.inner_text()).strip()
                if not name:
                    continue

                link_el = await card.query_selector('a[href*="/product/"]')
                if not link_el:
                    continue
                href = await link_el.get_attribute("href")
                if not href:
                    continue
                link = self.BASE_URL + href

                price_el = await card.query_selector("[data-meta-price]")
                if not price_el:
                    continue
                price_str = await price_el.get_attribute("data-meta-price")
                if not price_str:
                    continue
                try:
                    price_clean = price_str.replace(
                        ' ', '').replace(
                            '\xa0', '').replace(
                                ',', '.')
                    price = int(price_clean)
                except ValueError:
                    continue

                stmt = select(ProductModel).where(ProductModel.url == link)
                result = await db.execute(stmt)
                existing_product = result.scalar_one_or_none()

                if existing_product:

                    if existing_product.price != price:
                        old_price = existing_product.price
                        change_amount = price - old_price
                        if change_amount < 0:
                            event_type = "depreciate"
                            action = "упала"
                        if change_amount > 0:
                            event_type = "rise"
                            action = "поднялась"
                        existing_product.price = price
                        saved_count += 1
                        extra_data = {
                            "message": f"Цена товара '{name}' {action} на {abs(change_amount):,} руб.",
                            "old_price": old_price,
                            "new_price": price,
                            "change_amount": change_amount,
                            "action": action
                        }
                        await send_product_event(event_type,
                                                 existing_product,
                                                 extra_data)
                else:
                    continue
            except Exception:
                continue

        if saved_count > 0:
            await db.commit()
            print(f"Изменений в цене: {saved_count}")
        else:
            print("Нет изменений в цене")
