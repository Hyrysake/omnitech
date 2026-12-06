"""Integration-тести стрічки відстеження: GET /users/me/orders/{id}/events і /admin/orders/{id}/events."""

from sqlalchemy import func, select

from app.core import events
from app.models import Order
from app.models.order_event import OrderStatusEvent
from app.seed.__main__ import SEEDERS
from tests.conftest import auth_headers

ORDER = {
    'customer_name': 'Олена Коваль',
    'phone': '+380501234567',
    'email': 'olena@example.com',
    'address': 'м. Луцьк, вул. Лесі Українки, 12',
}


def place_order(client, product, headers=None):
    body = {**ORDER, 'items': [{'product_id': product.id, 'quantity': 1}]}
    response = client.post('/api/v1/orders', json=body, headers=headers or {})
    assert response.status_code == 201
    return response.json()['id']


def set_status(client, admin_headers, order_id, status):
    return client.patch(f'/api/v1/admin/orders/{order_id}', json={'status': status}, headers=admin_headers)


def my_events(client, order_id, headers):
    return client.get(f'/api/v1/users/me/orders/{order_id}/events', headers=headers)


def test_new_order_has_one_new_event(client, product, user_headers):
    # Arrange / Act
    order_id = place_order(client, product, user_headers)
    response = my_events(client, order_id, user_headers)
    # Assert
    assert response.status_code == 200
    body = response.json()
    assert set(body[0]) == {'status', 'label', 'note', 'created_at', 'synthetic'}
    assert [(item['status'], item['label'], item['note'], item['synthetic']) for item in body] == [
        ('new', 'Нове', 'Замовлення оформлено', False)]


def test_status_change_adds_event_with_note(client, product, user_headers, admin_headers):
    order_id = place_order(client, product, user_headers)

    set_status(client, admin_headers, order_id, 'processing')
    body = my_events(client, order_id, user_headers).json()

    assert [item['status'] for item in body] == ['new', 'processing']
    assert body[1]['label'] == 'В обробці'
    assert body[1]['note'] == 'Замовлення прийнято в роботу'
    for status in ('shipped', 'completed'):                  # кілька переходів поспіль дають кілька рядків
        set_status(client, admin_headers, order_id, status)
    assert [item['status'] for item in my_events(client, order_id, user_headers).json()] == [
        'new', 'processing', 'shipped', 'completed']


def test_same_status_again_writes_nothing(client, db, product, user_headers, admin_headers):
    order_id = place_order(client, product, user_headers)

    set_status(client, admin_headers, order_id, 'new')       # статус уже «new»

    assert db.scalar(select(func.count()).select_from(OrderStatusEvent)) == 1


def test_guest_order_gets_an_event_visible_to_admin(client, product, admin_headers):
    order_id = place_order(client, product)                  # без токена: замовлення гостя

    response = client.get(f'/api/v1/admin/orders/{order_id}/events', headers=admin_headers)

    assert response.status_code == 200
    assert [item['status'] for item in response.json()] == ['new']


def test_order_without_events_gets_synthetic_list(client, db, user, user_headers):
    # Arrange: замовлення, створене «до появи стрічки» (вставлене напряму, без події)
    order = Order(user_id=user.id, customer_name='Олена', phone='+380501234567', email='o@example.com',
                  address='м. Луцьк, вул. Тестова, 1', total=500, status='shipped')
    db.add(order)
    db.commit()
    # Act
    body = my_events(client, order.id, user_headers).json()
    # Assert
    assert [(item['status'], item['synthetic']) for item in body] == [('new', True), ('shipped', True)]


def test_foreign_order_is_404(client, product, make_user, user_headers):
    order_id = place_order(client, product, user_headers)
    other = make_user(email='other@test.example')

    response = my_events(client, order_id, auth_headers(other))

    assert response.status_code == 404
    assert response.json()['detail'] == 'Замовлення не знайдено.'


def test_unknown_order_is_404(client, user_headers):
    assert my_events(client, 999, user_headers).status_code == 404


def test_events_need_token(client, product, user_headers):
    order_id = place_order(client, product, user_headers)

    assert client.get(f'/api/v1/users/me/orders/{order_id}/events').status_code == 401
    assert client.get(f'/api/v1/admin/orders/{order_id}/events').status_code == 401


def test_admin_endpoint_is_forbidden_for_client(client, product, user_headers):
    order_id = place_order(client, product, user_headers)

    response = client.get(f'/api/v1/admin/orders/{order_id}/events', headers=user_headers)

    assert response.status_code == 403


def test_admin_sees_any_order_and_404_for_unknown(client, product, user_headers, admin_headers):
    order_id = place_order(client, product, user_headers)

    assert client.get(f'/api/v1/admin/orders/{order_id}/events', headers=admin_headers).status_code == 200
    assert client.get('/api/v1/admin/orders/999/events', headers=admin_headers).status_code == 404
    assert client.get('/api/v1/admin/orders/0/events', headers=admin_headers).status_code == 422


def test_deleting_order_removes_its_events(client, db, product, user_headers, admin_headers):
    order_id = place_order(client, product, user_headers)
    set_status(client, admin_headers, order_id, 'processing')

    response = client.delete(f'/api/v1/admin/orders/{order_id}', headers=admin_headers)

    assert response.status_code == 204
    assert db.scalar(select(func.count()).select_from(OrderStatusEvent)) == 0


def test_broken_subscriber_does_not_break_order_or_timeline(client, product, user_headers):
    # Arrange: ще один підписник, який падає
    def broken(**_):
        raise RuntimeError('зламаний підписник')
    events.subscribe('order_created', broken)
    try:
        # Act
        order_id = place_order(client, product, user_headers)
    finally:
        events.unsubscribe('order_created', broken)
    # Assert: замовлення є, а наша подія записана
    assert [item['status'] for item in my_events(client, order_id, user_headers).json()] == ['new']


def test_seed_backfills_history_of_demo_orders(db, client):
    # Arrange / Act: так само, як у main(): усі seeders, потім один commit
    for seeder in SEEDERS:
        seeder(db)
    db.commit()
    # Assert: замовлення 1-4 мають 4, 3, 2 і 1 крок
    steps = {order_id: db.scalar(select(func.count()).select_from(OrderStatusEvent)
                                 .where(OrderStatusEvent.order_id == order_id)) for order_id in (1, 2, 3, 4)}
    assert steps == {1: 4, 2: 3, 3: 2, 4: 1}
