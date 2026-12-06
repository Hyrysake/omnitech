"""Integration-тести сповіщень: /api/v1/notifications та їх створення на події замовлень."""

import pytest
from sqlalchemy import func, select

from app.models import User
from app.models.notification import Notification
from app.seed.__main__ import SEEDERS
from app.services import notifications as service
from tests.conftest import auth_headers

ORDER = {
    'customer_name': 'Олена Коваль',
    'phone': '+380501234567',
    'email': 'olena@example.com',
    'address': 'м. Луцьк, вул. Лесі Українки, 12',
}


def place_order(client, product, headers=None):
    body = {**ORDER, 'items': [{'product_id': product.id, 'quantity': 1}]}
    return client.post('/api/v1/orders', json=body, headers=headers or {}).json()['id']


def add(db, user, count=1, prefix='Сповіщення'):
    """Кілька сповіщень користувачу напряму через сервіс."""
    return [service.create_notification(db, user.id, 'system', f'{prefix} {number}') for number in range(1, count + 1)]


def test_order_creates_notification_for_user_but_not_for_guest(client, product, user_headers):
    # Act
    order_id = place_order(client, product, user_headers)
    place_order(client, product)                                   # гість
    # Assert
    items = client.get('/api/v1/notifications', headers=user_headers).json()['items']
    assert [item['title'] for item in items] == [f'Замовлення №{order_id} оформлено']
    assert items[0]['order_id'] == order_id and items[0]['is_read'] is False


def test_status_change_creates_notification_with_label(client, product, user_headers, admin_headers):
    order_id = place_order(client, product, user_headers)

    client.patch(f'/api/v1/admin/orders/{order_id}', json={'status': 'shipped'}, headers=admin_headers)

    newest = client.get('/api/v1/notifications', headers=user_headers).json()['items'][0]
    assert newest['title'] == f'Замовлення №{order_id}: Відправлено'
    assert newest['body'] == 'Передано службі доставки'


def test_list_has_pagination_and_newest_first(client, db, user, user_headers):
    add(db, user, count=5)

    page = client.get('/api/v1/notifications?size=2&page=2', headers=user_headers).json()

    assert (page['total'], page['pages'], page['page']) == (5, 3, 2)
    assert [item['title'] for item in page['items']] == ['Сповіщення 3', 'Сповіщення 2']


def test_unread_filter_and_count(client, db, user, user_headers):
    first, _second = add(db, user, count=2)
    client.post(f'/api/v1/notifications/{first.id}/read', headers=user_headers)

    unread = client.get('/api/v1/notifications?unread=true', headers=user_headers).json()
    count = client.get('/api/v1/notifications/unread-count', headers=user_headers).json()

    assert unread['total'] == 1 and count == {'count': 1}


def test_mark_read_is_idempotent(client, db, user, user_headers):
    [item] = add(db, user)

    first = client.post(f'/api/v1/notifications/{item.id}/read', headers=user_headers)
    second = client.post(f'/api/v1/notifications/{item.id}/read', headers=user_headers)

    assert first.status_code == second.status_code == 200
    assert second.json()['is_read'] is True


def test_foreign_notification_is_404_for_read_and_delete(client, db, admin, user_headers):
    [foreign] = add(db, admin)

    read = client.post(f'/api/v1/notifications/{foreign.id}/read', headers=user_headers)
    delete = client.delete(f'/api/v1/notifications/{foreign.id}', headers=user_headers)

    assert read.status_code == delete.status_code == 404
    assert read.json()['detail'] == 'Сповіщення не знайдено.'
    assert db.get(Notification, foreign.id) is not None            # чуже сповіщення ціле


def test_read_all_returns_updated_number_and_spares_foreign_rows(client, db, user, admin, user_headers):
    add(db, user, count=3)
    add(db, admin)

    response = client.post('/api/v1/notifications/read-all', headers=user_headers)

    assert response.json() == {'updated': 3}
    assert service.unread_count(db, admin) == 1


def test_delete_own_notification_gives_204(client, db, user, user_headers):
    [item] = add(db, user)

    response = client.delete(f'/api/v1/notifications/{item.id}', headers=user_headers)

    assert response.status_code == 204
    assert db.scalar(select(func.count()).select_from(Notification)) == 0


@pytest.mark.parametrize('method, path', [
    ('get', '/api/v1/notifications'),
    ('get', '/api/v1/notifications/unread-count'),
    ('post', '/api/v1/notifications/1/read'),
    ('post', '/api/v1/notifications/read-all'),
    ('delete', '/api/v1/notifications/1'),
])
def test_every_endpoint_needs_a_token(client, method, path):
    assert getattr(client, method)(path).status_code == 401


@pytest.mark.parametrize('query', ['size=0', 'unread=maybe'])
def test_list_rejects_bad_query(client, user_headers, query):
    assert client.get(f'/api/v1/notifications?{query}', headers=user_headers).status_code == 422


def test_deleting_user_removes_his_notifications(db, user):
    add(db, user, count=2)

    db.delete(db.get(User, user.id))
    db.commit()

    assert db.scalar(select(func.count()).select_from(Notification)) == 0


def test_seed_is_idempotent_and_gives_client_unread_items(db, client):
    # Arrange / Act: seeders двічі, як при повторному старті з SEED_ON_START
    for _ in range(2):
        for seeder in SEEDERS:
            seeder(db)
        db.commit()
    # Assert: 4 сповіщення клієнта, не менше двох непрочитаних
    client_user = db.scalar(select(User).where(User.email == 'client@omnitech.example'))
    rows = db.scalars(select(Notification).where(Notification.user_id == client_user.id)).all()
    assert len(rows) == 4
    assert sum(1 for row in rows if not row.is_read) >= 2
    headers = auth_headers(client_user)
    assert client.get('/api/v1/notifications/unread-count', headers=headers).json()['count'] >= 2
