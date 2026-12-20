"""Настройка подключения к базе данных SQLite."""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

DATABASE_URL = "sqlite:///./data/database.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Базовый класс моделей базы данных."""

    pass


def get_db():
    """Создает сессию для работы с базой данных."""
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
