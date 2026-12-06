"""Схеми сповіщень."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import OutputModel


class NotificationOut(OutputModel):
    id: int
    kind: str = Field(description='order_created, order_status_changed або system', examples=['order_status_changed'])
    title: str = Field(examples=['Замовлення №3: Відправлено'])
    body: str
    order_id: int | None = Field(description='Замовлення, про яке сповіщення (null, якщо його вже видалено)')
    is_read: bool
    created_at: datetime


class UnreadCountOut(BaseModel):
    count: int = Field(description='Скільки сповіщень ще не прочитано')


class ReadAllOut(BaseModel):
    updated: int = Field(description='Скільки сповіщень було позначено прочитаними')
