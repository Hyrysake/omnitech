"""Схема відповіді повторного замовлення."""

from pydantic import Field

from app.schemas.common import OutputModel
from app.schemas.order import ProductShort


class ReorderItem(OutputModel):
    product_id: int
    quantity: int


class ReorderLine(OutputModel):
    product: ProductShort
    quantity: int
    line_total: int = Field(description='Кількість × сьогоднішня ціна, грн')
    old_price: int = Field(description='Ціна за штуку в тому замовленні, грн')
    price_changed: bool


class ReorderOut(OutputModel):
    order_id: int
    items: list[ReorderItem] = Field(description='Готово для кошика в браузері (localStorage)')
    lines: list[ReorderLine]
    total: int = Field(description='Сума за сьогоднішніми цінами, грн')
    previous_total: int = Field(description='Сума за цінами старого замовлення (без знижки), грн')
    price_changed: bool
