"""ЗАГЛУШКА бази lab09-base. Справжній файл напише 3-andrii і замінить цей цілком.

Базовий сервіс замовлень (services/orders.py) уже викликає ці три функції, тому їхні імена й підписи
в справжньому файлі МАЮТЬ ЗБЕРЕГТИСЯ (див. FEATURE-BRIEFS.md). Заглушка нічого не робить: знижок немає.
"""


def quote(db, code, subtotal, user=None):
    """Перевіряє промокод для суми subtotal (грн, до знижки).

    Повертає None, якщо код не передано; {'code': 'OMNI10', 'discount': 450} — якщо код діє;
    кидає UnprocessableError(..., field='promo_code'), якщо код невідомий, вимкнений чи вичерпаний.
    """
    return None


def record(db, order, applied):
    """Записує використання коду (рядок order_promos, used_count + 1). Без commit: його робить create_order."""


def annotate(db, orders):
    """Додає кожному замовленню зі списку атрибути order.discount (int) і order.promo_code (str або None)."""
