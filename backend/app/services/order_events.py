"""Історія статусів замовлення: запис змін і читання для стрічки відстеження.

Сервіс замовлень (services/orders.py) про цей файл нічого не знає: він лише викликає events.emit(...).
Тут обробники підписуються на ці події функцією register(), яку main.py викликає один раз.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import events
from app.models import Order, OrderStatus
from app.models.order_event import OrderStatusEvent

# Назва статусу для людини. Той самий словник потрібен сповіщенням, тому він тут, в одному місці
STATUS_LABELS = {
    OrderStatus.NEW: 'Нове',
    OrderStatus.PROCESSING: 'В обробці',
    OrderStatus.SHIPPED: 'Відправлено',
    OrderStatus.COMPLETED: 'Виконано',
    OrderStatus.CANCELLED: 'Скасовано',
}

# Пояснення до кожного статусу (текст у стрічці й у сповіщенні)
STATUS_NOTES = {
    OrderStatus.NEW: 'Статус повернуто на «Нове»',
    OrderStatus.PROCESSING: 'Замовлення прийнято в роботу',
    OrderStatus.SHIPPED: 'Передано службі доставки',
    OrderStatus.COMPLETED: 'Замовлення отримано',
    OrderStatus.CANCELLED: 'Замовлення скасовано',
}

CREATED_NOTE = 'Замовлення оформлено'


def _add_event(db: Session, order: Order, status: OrderStatus, note: str) -> None:
    """Дописує рядок в журнал і зберігає його. Обробники події самі роблять commit (так вимагає events.py)."""
    db.add(OrderStatusEvent(order_id=order.id, status=OrderStatus(status).value, note=note))
    db.commit()


def on_order_created(*, db: Session, order: Order, **_) -> None:
    """Нове замовлення (також від гостя): перший запис журналу — статус «Нове»."""
    _add_event(db, order, OrderStatus.NEW, CREATED_NOTE)


def on_order_status_changed(*, db: Session, order: Order, new_status: OrderStatus, **_) -> None:
    """Адмін змінив статус: записуємо новий статус з готовим поясненням."""
    _add_event(db, order, new_status, STATUS_NOTES[OrderStatus(new_status)])


def register() -> None:
    """Підписує обробники. Повторний виклик безпечний (events.subscribe ігнорує дублікати)."""
    events.subscribe('order_created', on_order_created)
    events.subscribe('order_status_changed', on_order_status_changed)


def _as_dict(status: OrderStatus, note: str, created_at, synthetic: bool) -> dict:
    return {'status': status, 'label': STATUS_LABELS[status], 'note': note,
            'created_at': created_at, 'synthetic': synthetic}


def _synthetic_events(order: Order) -> list[dict]:
    """Замовлення без записів (створене до появи стрічки): складаємо її з того, що знаємо. У базу нічого не пишемо.

    Дата зміни статусу невідома, тому поточний статус показуємо на момент створення: краще чесно
    показати «статус такий», ніж вигадати дату, якої ніхто не фіксував.
    """
    result = [_as_dict(OrderStatus.NEW, CREATED_NOTE, order.created_at, True)]
    if order.status != OrderStatus.NEW:
        result.append(_as_dict(order.status, STATUS_NOTES[order.status], order.created_at, True))
    return result


def list_events(db: Session, order: Order) -> list[dict]:
    """Історія замовлення від найстарішого запису до найновішого."""
    rows = db.scalars(select(OrderStatusEvent).where(OrderStatusEvent.order_id == order.id)
                      .order_by(OrderStatusEvent.id)).all()
    if not rows:
        return _synthetic_events(order)
    return [_as_dict(OrderStatus(row.status), row.note, row.created_at, False) for row in rows]
