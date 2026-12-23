from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    # 若运行期间数据库文件被外部清空，自动重建连接池与表结构，防止 SQLite 只读句柄报错
    if not settings.database_path.exists():
        engine.dispose()
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
