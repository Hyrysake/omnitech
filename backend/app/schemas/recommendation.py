"""Схеми відповіді для порівняння товарів (GET /products/compare)."""

from pydantic import Field

from app.schemas.catalog import ProductOutV2
from app.schemas.common import OutputModel


class CompareRow(OutputModel):
    """Один рядок таблиці порівняння: одна характеристика для всіх товарів."""

    key: str = Field(description='Службова назва рядка', examples=['price'])
    label: str = Field(description='Підпис рядка для людини', examples=['Ціна, грн'])
    values: list[str | int | float | bool | None] = Field(
        description='Значення, по одному на товар (у тому ж порядку, що й products)')
    best: int | None = Field(
        description='Індекс найкращого товару в products або null, якщо «найкращого» немає',
        examples=[0])


class CompareOut(OutputModel):
    """Результат порівняння: знайдені товари, номери яких не знайшли, і готові рядки таблиці."""

    products: list[ProductOutV2]
    missing: list[int] = Field(description='Номери, яких немає в каталозі', examples=[[999]])
    rows: list[CompareRow]
