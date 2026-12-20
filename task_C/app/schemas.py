"""Схемы входных параметров и результатов задач."""

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Данные для входа пользователя."""

    username: str
    password: str


class TokenResponse(BaseModel):
    """Ответ после успешной авторизации."""

    access_token: str
    token_type: str = "bearer"


class TestTaskParameters(BaseModel):
    """Параметры тестовых вычислений."""

    seconds: int = Field(ge=1, le=60)


class TestTaskResult(BaseModel):
    """Результат тестовых вычислений."""

    iterations: int
    checksum: int
    elapsed_seconds: float


class PrimeTaskParameters(BaseModel):
    """Параметры поиска простых чисел."""

    seconds: int = Field(ge=5, le=60)


class PrimeTaskResult(BaseModel):
    """Результат поиска простых чисел."""

    prime_count: int
    largest_prime: int
    elapsed_seconds: float


class RunRequest(BaseModel):
    """Запрос на запуск задачи."""

    task_type: str
    parameters: dict
