"""Integration-тести: сервіс замовлень сповіщає про створення замовлення і зміну статусу (app/core/events.py)."""

import pytest

from app.core import events

ORDER = {
    'customer_name': 'Олена Коваль',
    'phone': '+380501234567',
    'email': 'olena@example.com',
    'address': 'м. Луцьк, вул. Лесі Українки, 12',
}


@pytest.fixture
def recorded():
    """Підписує «магнітофон» на обидві події й повертає список отриманого. Після тесту підписку знімає."""
    log = []

    def on_created(**payload):
        log.append(('order_created', payload))

    def on_changed(**payload):
        log.append(('order_status_changed', payload))

    events.subscribe('order_created', on_created)
    events.subscribe('order_status_changed', on_changed)
    yield log
    events.unsubscribe('order_created', on_created)
    events.unsubscribe('order_status_changed', on_changed)


def place_order(client, product, headers=None):
    body = {**ORDER, 'items': [{'product_id': product.id, 'quantity': 2}]}
    return client.post('/api/v1/orders', json=body, headers=headers or {})


def test_creating_an_order_emits_order_created(client, product, recorded):
    response = place_order(client, product)

    assert response.status_code == 201
    assert [name for name, _ in recorded] == ['order_created']
    payload = recorded[0][1]
    assert payload['order'].id == response.json()['id']
    assert payload['db'] is not None


def test_status_change_emits_event_with_old_and_new_status(client, product, admin_headers, recorded):
    order_id = place_order(client, product).json()['id']
    recorded.clear()

    client.patch(f'/api/v1/admin/orders/{order_id}', json={'status': 'shipped'}, headers=admin_headers)

    assert [name for name, _ in recorded] == ['order_status_changed']
    payload = recorded[0][1]
    assert (payload['old_status'], payload['new_status']) == ('new', 'shipped')
    assert payload['order'].id == order_id


def test_same_status_again_emits_nothing(client, product, admin_headers, recorded):
    order_id = place_order(client, product).json()['id']
    recorded.clear()

    client.patch(f'/api/v1/admin/orders/{order_id}', json={'status': 'new'}, headers=admin_headers)

    assert recorded == []


def test_broken_subscriber_does_not_break_the_order(client, product):
    def broken(**payload):
        raise RuntimeError('помилка підписника')

    events.subscribe('order_created', broken)
    try:
        response = place_order(client, product)
    finally:
        events.unsubscribe('order_created', broken)

    assert response.status_code == 201


def test_invalid_order_emits_nothing(client, recorded):
    response = client.post('/api/v1/orders', json={**ORDER, 'items': [{'product_id': 999, 'quantity': 1}]})

    assert response.status_code == 404
    assert recorded == []


def test_new_order_has_zero_discount_in_response(client, product):
    order = place_order(client, product).json()

    assert order['discount'] == 0
    assert order['promo_code'] is None
    assert order['total'] == product.price * 2
