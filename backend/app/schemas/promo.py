"""Схеми промокодів: перевірка в кошику та адміністрування."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import InputModel, OutputModel
from app.schemas.order import CartIn

MAX_PERCENT = 90          # знижка понад 90 % — майже безкоштовний товар, тому відсоток обмежено
MAX_FIXED = 100_000       # найбільша фіксована знижка, грн
CODE_PATTERN = r'^[A-Za-z0-9_-]{3,40}$'


class PromoCheckIn(CartIn):
    """Код + кошик. Суму сервер рахує сам за цінами з бази: сума від клієнта йому не потрібна."""

    code: Annotated[str, Field(min_length=1, max_length=40, examples=['OMNI10'])]


class PromoCheckOut(OutputModel):
    code: str
    discount: int = Field(description='Знижка, грн')
    subtotal: int = Field(description='Сума кошика до знижки, грн')
    total: int = Field(description='До сплати зі знижкою, грн')
    description: str


class PromoCreate(InputModel):
    code: Annotated[str, Field(pattern=CODE_PATTERN, examples=['SPRING20'])]
    discount_type: Literal['percent', 'fixed']
    value: Annotated[int, Field(gt=0, le=MAX_FIXED, strict=True, examples=[10])]
    min_total: Annotated[int, Field(ge=0, le=10_000_000, strict=True)] = 0
    max_uses: Annotated[int | None, Field(ge=1, le=1_000_000, strict=True)] = None
    expires_at: datetime | None = None
    is_active: bool = True
    first_order_only: bool = False
    description: Annotated[str, Field(max_length=200)] = ''


class PromoUpdate(InputModel):
    """Змінити можна лише ці поля. Код, тип і розмір знижки змінювати не можна (extra='forbid' дасть 422):
    інакше старі замовлення «з кодом OMNI10» означали б вже іншу знижку."""

    is_active: bool | None = None
    description: Annotated[str | None, Field(max_length=200)] = None
    max_uses: Annotated[int | None, Field(ge=1, le=1_000_000, strict=True)] = None
    expires_at: datetime | None = None
    min_total: Annotated[int | None, Field(ge=0, le=10_000_000, strict=True)] = None


class PromoOut(OutputModel):
    id: int
    code: str
    discount_type: str
    value: int
    min_total: int
    max_uses: int | None
    used_count: int
    expires_at: datetime | None
    is_active: bool
    first_order_only: bool
    description: str
    created_at: datetime
