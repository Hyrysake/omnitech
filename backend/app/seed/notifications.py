"""Демонстраційна історія статусів і сповіщення для демо-замовлень.

Демо-замовлення вставляє seed/orders.py напряму, без подій, тому їхньої історії ще немає:
тут її дописуємо. Обидві частини ідемпотентні: якщо таблиця вже має рядки, нічого не додаємо,
тож повторний запуск (SEED_ON_START на кожному старті) не дублює дані.
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Order, OrderStatus, User
from app.models.notification import Notification
from app.models.order_event import OrderStatusEvent
from app.services.order_events import CREATED_NOTE, STATUS_LABELS, STATUS_NOTES

CLIENT_EMAIL = 'client@omnitech.example'

# Шлях замовлення без скасування: стільки кроків пройдено, скільки стоїть до поточного статусу включно
HAPPY_PATH = [OrderStatus.NEW, OrderStatus.PROCESSING, OrderStatus.SHIPPED, OrderStatus.COMPLETED]


def _steps_of(order: Order) -> list[OrderStatus]:
    """Статуси, які замовлення вже пройшло. Скасоване: оформлено, потім скасовано."""
    if order.status == OrderStatus.CANCELLED:
        return [OrderStatus.NEW, OrderStatus.CANCELLED]
    return HAPPY_PATH[:HAPPY_PATH.index(order.status) + 1]


def _backfill_events(db: Session, orders: list[Order]) -> None:
    """Кожен крок — наступного дня після попереднього, від дати замовлення (так стрічка виглядає правдоподібно)."""
    if db.scalar(select(OrderStatusEvent.id).limit(1)) is not None:
        return
    for order in orders:
        for day, status in enumerate(_steps_of(order)):
            note = CREATED_NOTE if status == OrderStatus.NEW else STATUS_NOTES[status]
            db.add(OrderStatusEvent(order_id=order.id, status=status.value, note=note,
                                    created_at=order.created_at + timedelta(days=day)))
    db.flush()


def _client_notifications(db: Session, orders: list[Order]) -> None:
    """Для кожного замовлення клієнта: «оформлено» і (якщо статус уже не «Нове») повідомлення про поточний статус.

    «Оформлено» для виконаного замовлення вже прочитане, решта чекає на прочитання: на сторінці є що показати.
    """
    if db.scalar(select(Notification.id).limit(1)) is not None:
        return
    client_id = db.scalar(select(User.id).where(User.email == CLIENT_EMAIL))
    if client_id is None:
        return
    for order in orders:
        if order.user_id != client_id:
            continue
        done = order.status == OrderStatus.COMPLETED
        db.add(Notification(user_id=client_id, kind='order_created', title=f'Замовлення №{order.id} оформлено',
                            body=f'Сума до сплати: {order.total:,} грн.'.replace(',', ' '), order_id=order.id,
                            is_read=done, created_at=order.created_at))
        if order.status != OrderStatus.NEW:
            steps = _steps_of(order)
            db.add(Notification(user_id=client_id, kind='order_status_changed',
                                title=f'Замовлення №{order.id}: {STATUS_LABELS[order.status]}',
                                body=STATUS_NOTES[order.status], order_id=order.id, is_read=False,
                                created_at=order.created_at + timedelta(days=len(steps) - 1)))
    db.flush()


def seed_notifications(db: Session) -> None:
    orders = list(db.scalars(select(Order).order_by(Order.id)))
    _backfill_events(db, orders)
    _client_notifications(db, orders)
