"""Схема відповіді для стрічки відстеження замовлення."""

from datetime import datetime

from pydantic import Field

from app.models.order import OrderStatus
from app.schemas.common import OutputModel


class OrderEventOut(OutputModel):
    status: OrderStatus
    label: str = Field(description='Назва статусу українською', examples=['В обробці'])
    note: str = Field(description='Пояснення до зміни', examples=['Замовлення прийнято в роботу'])
    created_at: datetime
    synthetic: bool = Field(description='true: запису в базі немає, його складено з поточного статусу (старе замовлення)')
