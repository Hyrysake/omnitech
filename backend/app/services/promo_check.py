"""Перевірка промокоду для кошика (POST /promos/check).

Окремий файл, бо тут потрібні і services/promos.py, і services/orders.py, а orders.py сам імпортує promos.py:
в одному файлі вийшов би циклічний імпорт.
"""

from sqlalchemy.orm import Session

from app.models import User
from app.schemas.promo import PromoCheckIn
from app.services import orders as orders_service
from app.services import promos as promos_service


def check_cart(db: Session, data: PromoCheckIn, user: User | None) -> dict:
    """Суму бере з бази (preview_cart), а не з браузера: підставити собі «велику суму» не вийде."""
    subtotal = orders_service.preview_cart(db, data.items)['total']
    promo, discount = promos_service.evaluate(db, data.code, subtotal, user, field='code')
    return {'code': promo.code, 'discount': discount, 'subtotal': subtotal,
            'total': subtotal - discount, 'description': promo.description}
