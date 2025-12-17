from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from config import DATABASE_URL

engine = create_async_engine(DATABASE_URL)
DBSession = async_sessionmaker(bind=engine, autoflush=False,
                         autocommit=False,
                         class_=AsyncSession)


async def get_db():
    db = DBSession()
    try:
        yield db
    finally:
        await db.close()
