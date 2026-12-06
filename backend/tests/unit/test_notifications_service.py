"""Unit-тести сповіщень (services/notifications.py): обробники подій, обрізання старих, власність."""

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.core.errors import NotFoundError
from app.db.pagination import PageParams
from app.models import Order, OrderStatus
from app.models.notification import Notification
from app.services import notifications as service


@pytest.fixture
def make_order(db):
    def _make(user=None, total=45000):
        order = Order(user_id=user.id if user else None, customer_name='Олена Коваль', phone='+380501234567',
                      email='olena@example.com', address='м. Луцьк, вул. Лесі Українки, 12', total=total)
        db.add(order)
        db.commit()
        return order
    return _make


def all_notifications(db):
    return db.scalars(select(Notification).order_by(Notification.id)).all()


def test_created_handler_notifies_the_buyer(db, user, make_order):
    # Arrange
    order = make_order(user, total=45000)
    # Act
    service.on_order_created(db=db, order=order)
    # Assert
    [item] = all_notifications(db)
    assert item.user_id == user.id and item.order_id == order.id
    assert item.kind == 'order_created'
    assert item.title == f'Замовлення №{order.id} оформлено'
    assert '45 000 грн' in item.body
    assert item.is_read is False


def test_created_handler_ignores_guest_order(db, make_order):
    order = make_order(user=None)

    service.on_order_created(db=db, order=order)

    assert all_notifications(db) == []


def test_status_handler_uses_label_and_note(db, user, make_order):
    order = make_order(user)

    service.on_order_status_changed(db=db, order=order, old_status=OrderStatus.NEW, new_status=OrderStatus.SHIPPED)

    [item] = all_notifications(db)
    assert item.kind == 'order_status_changed'
    assert item.title == f'Замовлення №{order.id}: Відправлено'
    assert item.body == 'Передано службі доставки'


def test_prune_keeps_only_newest_rows_of_that_user(db, user, admin, monkeypatch):
    # Arrange: ліміт 10 (мінімум, який дозволяють налаштування); у адміна своє сповіщення, його чіпати не можна
    monkeypatch.setattr(settings, 'notifications_keep', 10)
    service.create_notification(db, admin.id, 'system', 'Для адміна')
    # Act
    for number in range(1, 13):
        service.create_notification(db, user.id, 'system', f'Сповіщення {number}')
    # Assert
    titles = [item.title for item in all_notifications(db) if item.user_id == user.id]
    assert titles == [f'Сповіщення {number}' for number in range(3, 13)]
    assert db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == admin.id)) == 1


def test_mark_read_of_foreign_notification_raises_not_found(db, user, admin):
    foreign = service.create_notification(db, admin.id, 'system', 'Чуже')

    with pytest.raises(NotFoundError):
        service.mark_read(db, user, foreign.id)
    assert db.get(Notification, foreign.id).is_read is False


def test_mark_all_read_touches_only_own_rows(db, user, admin):
    service.create_notification(db, user.id, 'system', 'A')
    service.create_notification(db, user.id, 'system', 'B')
    service.create_notification(db, admin.id, 'system', 'Чуже')

    updated = service.mark_all_read(db, user)

    assert updated == 2
    assert service.unread_count(db, user) == 0
    assert service.unread_count(db, admin) == 1
    assert service.mark_all_read(db, user) == 0           # вдруге нічого змінювати
