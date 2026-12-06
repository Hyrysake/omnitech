"""Integration тести повторного замовлення: POST /api/v1/orders/{id}/reorder."""

import pytest

from app.models import Order, OrderStatus
from app.models.promo import OrderPromo, PromoCode
from tests.conftest import auth_headers


def place_order(client, headers, lines):
    """Оформлює замовлення через API; lines — список (товар, кількість)."""
    response = client.post('/api/v1/orders', headers=headers, json={
        'items': [{'product_id': product.id, 'quantity': quantity} for product, quantity in lines],
        'customer_name': 'Олена Коваль', 'phone': '+380501234567', 'email': 'olena@example.com',
        'address': 'м. Луцьк, вул. Лесі Українки, 12'})
    return response.json()


def test_reorder_returns_cart_items_with_same_prices(client, make_product, user_headers):
    laptop, mouse = make_product(name='Ноутбук', price=25000), make_product(name='Миша', price=800)
    order = place_order(client, user_headers, [(laptop, 1), (mouse, 3)])

    response = client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers)

    body = response.json()
    assert response.status_code == 200
    assert body['order_id'] == order['id']
    assert body['items'] == [{'product_id': laptop.id, 'quantity': 1}, {'product_id': mouse.id, 'quantity': 3}]
    assert (body['total'], body['previous_total'], body['price_changed']) == (27400, 27400, False)
    assert [line['price_changed'] for line in body['lines']] == [False, False]
    assert body['lines'][1]['line_total'] == 2400


def test_reorder_flags_changed_price(client, db, product, user_headers):
    order = place_order(client, user_headers, [(product, 2)])
    product.price = 30000                         # магазин підняв ціну після покупки
    db.commit()

    body = client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers).json()

    assert body['price_changed'] is True
    assert (body['total'], body['previous_total']) == (60000, 50000)
    line = body['lines'][0]
    assert (line['old_price'], line['product']['price'], line['price_changed']) == (25000, 30000, True)


def test_reorder_flags_only_the_changed_line(client, db, make_product, user_headers):
    cheap, other = make_product(name='Кабель', price=100), make_product(name='Зарядка', price=500)
    order = place_order(client, user_headers, [(cheap, 1), (other, 1)])
    cheap.price = 90                              # ціна знизилась: це теж зміна
    db.commit()

    body = client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers).json()

    assert [line['price_changed'] for line in body['lines']] == [True, False]
    assert (body['total'], body['previous_total']) == (590, 600)


def test_reorder_of_foreign_order_is_404(client, make_user, product, user_headers):
    order = place_order(client, user_headers, [(product, 1)])
    other = make_user(email='other@test.example')

    response = client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=auth_headers(other))

    assert response.status_code == 404
    assert response.json()['detail'] == 'Замовлення не знайдено.'


def test_reorder_of_guest_order_is_404(client, product, user_headers):
    order = place_order(client, {}, [(product, 1)])        # замовлення гостя нікому з акаунтів не належить

    assert client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers).status_code == 404


def test_reorder_unknown_order_is_404(client, user_headers):
    assert client.post('/api/v1/orders/9999/reorder', headers=user_headers).status_code == 404


def test_reorder_without_token_is_401(client):
    assert client.post('/api/v1/orders/1/reorder').status_code == 401


@pytest.mark.parametrize('order_id', [0, 'abc', 99999999999], ids=['zero', 'text', 'huge'])
def test_reorder_invalid_id_is_422(client, user_headers, order_id):
    assert client.post(f'/api/v1/orders/{order_id}/reorder', headers=user_headers).status_code == 422


@pytest.mark.parametrize('status', list(OrderStatus))
def test_reorder_works_for_every_status(client, db, product, user_headers, status):
    order = place_order(client, user_headers, [(product, 1)])
    db.get(Order, order['id']).status = status
    db.commit()

    assert client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers).status_code == 200


def test_reorder_creates_no_order_and_touches_no_promo(client, db, product, user_headers):
    order = place_order(client, user_headers, [(product, 1)])

    client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers)

    assert db.query(Order).count() == 1
    assert db.query(OrderPromo).count() == 0


def test_reorder_uses_price_without_discount(client, db, product, user_headers):
    # Повторюємо замовлення, оформлене з промокодом: previous_total це сума за цінами, а не сума до сплати
    db.add(PromoCode(code='OMNI10', discount_type='percent', value=10))
    db.commit()
    order = client.post('/api/v1/orders', headers=user_headers, json={
        'items': [{'product_id': product.id, 'quantity': 1}], 'customer_name': 'Олена Коваль',
        'phone': '+380501234567', 'email': 'olena@example.com', 'address': 'м. Луцьк, вул. Лесі Українки, 12',
        'promo_code': 'OMNI10'}).json()

    body = client.post(f'/api/v1/orders/{order["id"]}/reorder', headers=user_headers).json()

    assert order['total'] == 22500
    assert (body['total'], body['previous_total'], body['price_changed']) == (25000, 25000, False)
