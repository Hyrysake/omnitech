"""Unit-тести історії статусів (services/order_events.py): обробники подій і читання стрічки."""

from datetime import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Order, OrderStatus
from app.models.order_event import OrderStatusEvent
from app.services import order_events as service

NOTES = {
    OrderStatus.PROCESSING: 'Замовлення прийнято в роботу',
    OrderStatus.SHIPPED: 'Передано службі доставки',
    OrderStatus.COMPLETED: 'Замовлення отримано',
    OrderStatus.CANCELLED: 'Замовлення скасовано',
    OrderStatus.NEW: 'Статус повернуто на «Нове»',
}


@pytest.fixture
def make_order(db):
    """Замовлення прямо в базі (без API й без подій): користувач або гість, будь-який статус."""
    def _make(user=None, status=OrderStatus.NEW):
        order = Order(user_id=user.id if user else None, customer_name='Олена Коваль', phone='+380501234567',
                      email='olena@example.com', address='м. Луцьк, вул. Лесі Українки, 12', total=1000,
                      status=status, created_at=datetime(2026, 10, 8, 12, 30))
        db.add(order)
        db.commit()
        return order
    return _make


def rows_of(db, order):
    return db.scalars(select(OrderStatusEvent).where(OrderStatusEvent.order_id == order.id)
                      .order_by(OrderStatusEvent.id)).all()


def test_created_handler_writes_new_event(db, make_order):
    # Arrange
    order = make_order()
    # Act
    service.on_order_created(db=db, order=order)
    # Assert
    rows = rows_of(db, order)
    assert [(row.status, row.note) for row in rows] == [('new', 'Замовлення оформлено')]


@pytest.mark.parametrize('status, note', list(NOTES.items()))
def test_status_handler_writes_note_for_each_status(db, make_order, status, note):
    # Arrange
    order = make_order()
    # Act
    service.on_order_status_changed(db=db, order=order, old_status=OrderStatus.NEW, new_status=status)
    # Assert
    row = rows_of(db, order)[0]
    assert (row.status, row.note) == (status.value, note)


def test_list_events_returns_oldest_first(db, make_order):
    order = make_order()
    service.on_order_created(db=db, order=order)
    service.on_order_status_changed(db=db, order=order, old_status=OrderStatus.NEW, new_status=OrderStatus.PROCESSING)
    service.on_order_status_changed(db=db, order=order, old_status=OrderStatus.PROCESSING, new_status=OrderStatus.SHIPPED)

    result = service.list_events(db, order)

    assert [item['status'] for item in result] == ['new', 'processing', 'shipped']
    assert not any(item['synthetic'] for item in result)
    assert result[1]['label'] == 'В обробці'


def test_synthetic_list_for_new_order_has_one_step(db, make_order):
    order = make_order(status=OrderStatus.NEW)

    result = service.list_events(db, order)

    assert [(item['status'], item['synthetic']) for item in result] == [('new', True)]
    assert result[0]['created_at'] == order.created_at
    assert db.scalar(select(func.count()).select_from(OrderStatusEvent)) == 0       # читання нічого не записує


def test_synthetic_list_for_shipped_order_has_two_steps(db, make_order):
    order = make_order(status=OrderStatus.SHIPPED)

    result = service.list_events(db, order)

    assert [item['status'] for item in result] == ['new', 'shipped']
    assert all(item['synthetic'] for item in result)
    assert result[1]['created_at'] == order.created_at          # дата зміни невідома: беремо дату створення


def test_database_rejects_unknown_status(db, make_order):
    order = make_order()
    db.add(OrderStatusEvent(order_id=order.id, status='teleported', note=''))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
