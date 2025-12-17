from playwright.async_api import async_playwright
from sqlalchemy import select
from app.models.product import ProductModel
from app.db.session import AsyncSession


class CitilinkParser:
    BASE_URL = "https://www.citilink.ru"

    def __init__(self):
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

    async def parse_products(self, db: AsyncSession) -> None:
        cards = await self.page.query_selector_all(
            '[data-meta-name="SnippetProductVerticalLayout"]',
        )
        print(f"Найдено товаров: {len(cards)}")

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
                    price = int(price_str)
                except ValueError:
                    continue

                stmt = select(ProductModel).where(ProductModel.url == link)
                result = await db.execute(stmt)
                existing_product = result.scalar_one_or_none()

                if existing_product:

                    if existing_product.price != price:
                        existing_product.price = price
                        db.add(existing_product)
                        saved_count += 1
                        print(f"Обновлена цена для: {name}")
                else:

                    product = ProductModel(
                        title=name,
                        price=price,
                        url=link,
                    )
                    db.add(product)
                    saved_count += 1
                    print(f"Добавлен новый товар: {name}")

            except Exception as e:
                print(f"Ошибка при парсинге карточки: {e}")
                continue

        if saved_count > 0:
            await db.commit()
            print(f"Сохранено/обновлено товаров: {saved_count}")
        else:
            print("Нет новых товаров для сохранения")
