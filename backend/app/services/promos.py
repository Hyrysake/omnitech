"""Правила промокодів: перевірка коду, розмір знижки, запис використання.

Усі суми в проєкті цілі гривні (див. services/orders.py), тому знижка теж ціла. Правила округлення:
- відсоток: subtotal * value // 100, тобто округлення ВНИЗ (магазин не дарує зайву копійку);
- фіксована знижка: min(value, subtotal), тобто замовлення не може піти «в мінус»;
- знижка менша за 1 грн не має сенсу, тому такий код відхиляється з поясненням.

Три функції quote / record / annotate викликає services/orders.py, їхні підписи змінювати не можна.
"""

from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import UnprocessableError
from app.models import Order, User
from app.models.promo import OrderPromo, PromoCode


def normalize_code(code: str | None) -> str:
    """Прибирає пробіли й робить літери великими: користувач може ввести ' omni10 '."""
    return (code or '').strip().upper()


def utc_now() -> datetime:
    """Поточний час UTC БЕЗ часового поясу: у базі всі дати зберігаються саме так."""
    return datetime.now(UTC).replace(tzinfo=None)


def calculate_discount(discount_type: str, value: int, subtotal: int) -> int:
    """Чиста арифметика без бази, щоб її було легко перевірити тестами."""
    if discount_type == 'percent':
        amount = subtotal * value // 100
    else:
        amount = value
    return min(amount, subtotal)       # знижка ніколи не більша за суму замовлення


def _orders_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id)) or 0


def _check_usable(db: Session, promo: PromoCode | None, subtotal: int, user: User | None, field: str) -> None:
    """Кидає UnprocessableError з українським поясненням, якщо код не можна застосувати."""
    if promo is None or not promo.is_active:
        raise UnprocessableError('Промокод не знайдено або він вимкнений.', field=field)
    if promo.expires_at is not None and promo.expires_at <= utc_now():
        raise UnprocessableError('Термін дії промокоду минув.', field=field)
    if promo.max_uses is not None and promo.used_count >= promo.max_uses:
        raise UnprocessableError('Промокод уже використано максимальну кількість разів.', field=field)
    if subtotal < promo.min_total:
        raise UnprocessableError(f'Знижка діє для замовлень від {promo.min_total} грн.', field=field)
    if promo.first_order_only and (user is None or _orders_count(db, user) > 0):
        raise UnprocessableError('Промокод діє лише для першого замовлення зареєстрованого покупця.', field=field)


def find_promo(db: Session, code: str | None) -> PromoCode | None:
    """Шукає код без урахування регістру: у базі всі коди великими літерами."""
    normalized = normalize_code(code)
    if not normalized:
        return None
    return db.scalar(select(PromoCode).where(PromoCode.code == normalized))


def evaluate(db: Session, code: str, subtotal: int, user: User | None, field: str = 'promo_code') -> tuple[PromoCode, int]:
    """Перевіряє код і рахує знижку. Повертає (код із бази, знижка) або кидає помилку 422."""
    promo = find_promo(db, code)
    _check_usable(db, promo, subtotal, user, field)
    discount = calculate_discount(promo.discount_type, promo.value, subtotal)
    if discount < 1:
        raise UnprocessableError('Знижка для цієї суми дорівнює нулю.', field=field)
    return promo, discount


def quote(db: Session, code: str | None, subtotal: int, user: User | None = None, field: str = 'promo_code'):
    """Для create_order. None, якщо коду немає; інакше {'code': 'OMNI10', 'discount': 450}."""
    if not normalize_code(code):
        return None
    promo, discount = evaluate(db, code, subtotal, user, field)
    return {'code': promo.code, 'discount': discount}


def record(db: Session, order: Order, applied: dict) -> None:
    """Записує використання коду в ТІЙ САМІЙ транзакції, що й замовлення (commit робить create_order).

    Лічильник збільшує один атомарний UPDATE з умовою used_count < max_uses. Якщо два покупці
    одночасно беруть останнє використання, база пропустить лише одного, а в другого UPDATE змінить 0 рядків.
    Перевірка в quote() цього не гарантує: між нею і записом може вклинитись інший запит.
    """
    promo = find_promo(db, applied['code'])
    if promo is None:
        raise UnprocessableError('Промокод не знайдено або він вимкнений.', field='promo_code')
    db.add(OrderPromo(order_id=order.id, promo_id=promo.id, code=promo.code, discount=applied['discount']))
    result = db.execute(
        update(PromoCode)
        .where(PromoCode.id == promo.id, or_(PromoCode.max_uses.is_(None), PromoCode.used_count < PromoCode.max_uses))
        .values(used_count=PromoCode.used_count + 1)
    )
    if result.rowcount == 0:
        raise UnprocessableError('Промокод уже використано максимальну кількість разів.', field='promo_code')


def annotate(db: Session, orders: list[Order]) -> None:
    """Додає order.discount і order.promo_code. Один запит на весь список, а не по запиту на замовлення."""
    if not orders:
        return
    rows = db.scalars(select(OrderPromo).where(OrderPromo.order_id.in_([order.id for order in orders])))
    by_order = {row.order_id: row for row in rows}
    for order in orders:
        row = by_order.get(order.id)
        order.discount = row.discount if row else 0
        order.promo_code = row.code if row else None
