"""Аутентификация и проверка токенов пользователей."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Token, User, utc_now

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Создает защищенный хеш пароля с солью."""
    salt = secrets.token_hex(16)

    value = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 600000
    ).hex()

    return f"{salt}:{value}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверяет соответствие пароля сохраненному хешу."""
    salt, expected = stored_hash.split(":", 1)

    value = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 600000
    ).hex()

    return hmac.compare_digest(value, expected)


def hash_token(token: str) -> str:
    """Создает хеш токена для хранения в базе данных."""
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(db: Session, user: User) -> str:
    """Создает токен сроком действия один час."""
    token = secrets.token_urlsafe(32)

    db.add(Token(
        token_hash=hash_token(token),
        user_id=user.id,
        expires_at=utc_now() + timedelta(hours=1)
    ))

    db.commit()

    return token


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """Определяет пользователя по действующему токену."""
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Требуется авторизация"
        )

    token = db.scalar(
        select(Token).where(
            Token.token_hash == hash_token(credentials.credentials)
        )
    )

    if token is None or token.expires_at <= utc_now():
        raise HTTPException(
            status_code=401,
            detail="Недействительный или просроченный токен"
        )

    user = db.get(User, token.user_id)

    if user is None:
        raise HTTPException(status_code=401, detail="Пользователь не найден")

    return user
