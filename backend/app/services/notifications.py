"""Сповіщення всередині сайту: створення (за подіями замовлень) і керування ними користувачем."""

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import settings
from app.core.errors import NotFoundError
from app.db.pagination import PageParams, paginate
from app.models import Order, OrderStatus, User
from app.models.notification import Notification
from app.services.order_events import STATUS_LABELS, STATUS_NOTES


def _newest_first(statement):
    """Новіші зверху. created_at має точність до секунди, тому при рівності вирішує номер запису."""
    return statement.order_by(Notification.created_at.desc(), Notification.id.desc())


def _prune(db: Session, user_id: int) -> None:
    """Лишає користувачу лише notifications_keep найновіших сповіщень, старіші видаляє.

    Без цього таблиця росла б нескінченно: кожна зміна статусу додає рядок кожному покупцеві.
    """
    statement = _newest_first(select(Notification.id).where(Notification.user_id == user_id))
    old_ids = db.scalars(statement.offset(settings.notifications_keep)).all()
    if old_ids:
        db.execute(delete(Notification).where(Notification.id.in_(old_ids)))


def create_notification(db: Session, user_id: int, kind: str, title: str, body: str = '',
                        order_id: int | None = None) -> Notification:
    """Додає сповіщення, чистить застарілі й зберігає все одним commit."""
    notification = Notification(user_id=user_id, kind=kind, title=title, body=body, order_id=order_id)
    db.add(notification)
    db.flush()
    _prune(db, user_id)
    db.commit()
    return notification


def _money(amount: int) -> str:
    """45000 -> «45 000 грн» (пробіл між тисячами, як на сайті)."""
    return f'{amount:,}'.replace(',', ' ') + ' грн'


def on_order_created(*, db: Session, order: Order, **_) -> None:
    """Замовлення оформлено. Гостю сповіщати нікого (в нього немає акаунта), тому user_id=None пропускаємо."""
    if order.user_id is None:
        return
    create_notification(db, order.user_id, 'order_created', f'Замовлення №{order.id} оформлено',
                        f'Сума до сплати: {_money(order.total)}.', order.id)


def on_order_status_changed(*, db: Session, order: Order, new_status: OrderStatus, **_) -> None:
    """Адмін змінив статус: покупець бачить це в дзвіночку, не заходячи на сторінку замовлення."""
    if order.user_id is None:
        return
    status = OrderStatus(new_status)
    create_notification(db, order.user_id, 'order_status_changed',
                        f'Замовлення №{order.id}: {STATUS_LABELS[status]}', STATUS_NOTES[status], order.id)


def register() -> None:
    """Підписує обробники. Повторний виклик безпечний (events.subscribe ігнорує дублікати)."""
    events.subscribe('order_created', on_order_created)
    events.subscribe('order_status_changed', on_order_status_changed)


def list_notifications(db: Session, user: User, params: PageParams, unread_only: bool = False) -> dict:
    """Сторінка власних сповіщень, нові зверху. Чужих у вибірці немає взагалі (WHERE user_id)."""
    statement = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        statement = statement.where(Notification.is_read.is_(False))
    return paginate(db, _newest_first(statement), params)


def unread_count(db: Session, user: User) -> int:
    statement = select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.is_read.is_(False))
    return db.scalar(statement) or 0


def _get_own(db: Session, user: User, notification_id: int) -> Notification:
    """Чуже сповіщення — 404, а не 403: не підказуємо, що воно існує."""
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFoundError('Сповіщення не знайдено.')
    return notification


def mark_read(db: Session, user: User, notification_id: int) -> Notification:
    """Позначає прочитаним. Повторний виклик нічого не ламає (ідемпотентність)."""
    notification = _get_own(db, user, notification_id)
    notification.is_read = True
    db.commit()
    return notification


def mark_all_read(db: Session, user: User) -> int:
    """Позначає прочитаними всі НЕпрочитані сповіщення користувача й повертає, скільки їх було."""
    result = db.execute(update(Notification)
                        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
                        .values(is_read=True))
    db.commit()
    return result.rowcount


def delete_notification(db: Session, user: User, notification_id: int) -> None:
    notification = _get_own(db, user, notification_id)
    db.delete(notification)
    db.commit()
