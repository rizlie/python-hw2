"""Первичное заполнение базы данных."""

from sqlalchemy import select

from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import TaskType, User
from app.schemas import (
    PrimeTaskParameters,
    PrimeTaskResult,
    TestTaskParameters,
    TestTaskResult,
)


def seed_database():
    """Создает таблицы, тестовых пользователей и типы задач."""
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:

        users = [
            ("user1", "password1"),
            ("user2", "password2")
        ]

        for username, password in users:
            existing = db.scalar(
                select(User).where(User.username == username)
            )

            if existing is None:
                db.add(User(
                    username=username,
                    password_hash=hash_password(password)
                ))

        tasks = [
            (
                "test",
                "Тестовые вычисления заданной длительности",
                TestTaskParameters,
                TestTaskResult
            ),
            (
                "primes",
                "Поиск простых чисел заданной длительности",
                PrimeTaskParameters,
                PrimeTaskResult
            )
        ]

        for name, description, input_model, output_model in tasks:
            existing = db.scalar(
                select(TaskType).where(TaskType.name == name)
            )

            if existing is None:
                db.add(TaskType(
                    name=name,
                    description=description,
                    input_schema=input_model.model_json_schema(),
                    output_schema=output_model.model_json_schema()
                ))

        db.commit()


if __name__ == "__main__":
    seed_database()
    print("База данных успешно заполнена")
