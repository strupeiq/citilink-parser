from sqlmodel import SQLModel, Field


class ProductModel(SQLModel, table=True):
    __tablename__ = "products"
    id: int | None = Field(primary_key=True)
    title: str
    price: int
    url: str
