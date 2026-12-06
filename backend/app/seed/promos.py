"""Демонстраційні промокоди. Додаються лише в порожню таблицю, тому повторний запуск нічого не дублює."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.promo import PromoCode

# (код, тип, значення, мінімальна сума, лише перше замовлення, активний, опис)
PROMOS = [
    ('OMNI10', 'percent', 10, 0, False, True, 'Знижка 10 % на все'),
    ('WELCOME', 'fixed', 200, 2000, True, True, '200 грн на перше замовлення'),
    ('ARCHIVE15', 'percent', 15, 0, False, False, 'Архівний код'),     # вимкнений: щоб в адмінці був такий рядок
]


def seed_promos(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(PromoCode)):
        return
    for code, discount_type, value, min_total, first_order_only, is_active, description in PROMOS:
        db.add(PromoCode(code=code, discount_type=discount_type, value=value, min_total=min_total,
                         first_order_only=first_order_only, is_active=is_active, description=description))
    db.flush()
