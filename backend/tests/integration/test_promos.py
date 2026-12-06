"""Integration тести промокодів для покупця: POST /api/v1/promos/check та замовлення з промокодом."""

from datetime import timedelta

import pytest

from app.models import Order
from app.models.promo import OrderPromo, PromoCode
from app.seed.promos import seed_promos
from app.services.promos import utc_now


@pytest.fixture
def make_promo(db):
    def _make(code='OMNI10', **changes):
        fields = {'discount_type': 'percent', 'value': 10, 'min_total': 0}
        fields.update(changes)
        promo = PromoCode(code=code, **fields)
        db.add(promo)
        db.commit()
        return promo
    return _make


def cart(product, quantity=1):
    return [{'product_id': product.id, 'quantity': quantity}]


def order_body(product, quantity=1, **changes):
    body = {
        'items': cart(product, quantity),
        'customer_name': 'Олена Коваль',
        'phone': '+380501234567',
        'email': 'olena@example.com',
        'address': 'м. Луцьк, вул. Лесі Українки, 12',
    }
    body.update(changes)
    return body


# ---------- POST /promos/check ----------

def test_check_returns_discount_and_totals(client, product, make_promo):
    make_promo('OMNI10', description='Знижка 10 % на все')

    response = client.post('/api/v1/promos/check', json={'code': 'OMNI10', 'items': cart(product, 2)})

    assert response.status_code == 200
    assert response.json() == {'code': 'OMNI10', 'discount': 5000, 'subtotal': 50000, 'total': 45000,
                               'description': 'Знижка 10 % на все'}


def test_check_works_for_logged_in_user_and_ignores_case(client, product, make_promo, user_headers):
    make_promo('OMNI10')

    response = client.post('/api/v1/promos/check', json={'code': ' omni10 ', 'items': cart(product)},
                           headers=user_headers)

    assert response.status_code == 200
    assert response.json()['code'] == 'OMNI10'


def test_check_bad_code_is_422_on_field_code(client, product):
    response = client.post('/api/v1/promos/check', json={'code': 'NOPE', 'items': cart(product)})

    assert response.status_code == 422
    assert response.json()['errors'][0]['field'] == 'code'
    assert 'не знайдено' in response.json()['detail']


def test_check_ignores_unknown_products(client, product, make_promo):
    # Неіснуючий товар кошик пропускає (як і /cart/preview), знижка рахується з тих, що є
    make_promo('OMNI10')
    items = cart(product) + [{'product_id': 99999, 'quantity': 5}]

    response = client.post('/api/v1/promos/check', json={'code': 'OMNI10', 'items': items})

    assert response.json()['subtotal'] == 25000


@pytest.mark.parametrize('body', [
    {'code': 'OMNI10', 'items': []},                                  # порожній кошик
    {'code': '', 'items': [{'product_id': 1, 'quantity': 1}]},        # порожній код
    {'code': 'X' * 41, 'items': [{'product_id': 1, 'quantity': 1}]},  # код задовгий
    {'code': 'OMNI10', 'items': [{'product_id': 1, 'quantity': 1}], 'subtotal': 999999},   # суму від клієнта не приймаємо
    {'items': [{'product_id': 1, 'quantity': 1}]},                    # немає коду
], ids=['empty-items', 'empty-code', 'long-code', 'client-subtotal', 'no-code'])
def test_check_rejects_bad_body(client, body):
    response = client.post('/api/v1/promos/check', json=body)

    assert response.status_code == 422


def test_check_invalid_token_is_401(client, product, make_promo):
    # Недійсний токен не перетворюється тихо на гостя (так працює OptionalUser)
    make_promo('OMNI10')

    response = client.post('/api/v1/promos/check', json={'code': 'OMNI10', 'items': cart(product)},
                           headers={'Authorization': 'Bearer broken'})

    assert response.status_code == 401


# ---------- замовлення з промокодом ----------

def test_order_with_promo_stores_discount(client, db, product, make_promo):
    promo = make_promo('OMNI10')

    response = client.post('/api/v1/orders', json=order_body(product, 2, promo_code='omni10'))

    assert response.status_code == 201
    body = response.json()
    assert (body['total'], body['discount'], body['promo_code']) == (45000, 5000, 'OMNI10')
    assert body['items'][0]['price'] == 25000            # ціна товару на момент покупки лишається повною
    row = db.query(OrderPromo).one()
    assert (row.order_id, row.code, row.discount) == (body['id'], 'OMNI10', 5000)
    db.refresh(promo)
    assert promo.used_count == 1


def test_order_without_promo_has_zero_discount(client, product, make_promo):
    make_promo('OMNI10')

    body = client.post('/api/v1/orders', json=order_body(product)).json()

    assert (body['total'], body['discount'], body['promo_code']) == (25000, 0, None)


def test_bad_promo_rejects_order_and_creates_nothing(client, db, product):
    response = client.post('/api/v1/orders', json=order_body(product, promo_code='NOPE'))

    assert response.status_code == 422
    assert response.json()['errors'][0]['field'] == 'promo_code'
    assert db.query(Order).count() == 0


def test_exhausted_promo_rejects_order(client, db, product, make_promo):
    promo = make_promo('ONCE', max_uses=1)
    first = client.post('/api/v1/orders', json=order_body(product, promo_code='ONCE'))

    second = client.post('/api/v1/orders', json=order_body(product, promo_code='ONCE'))

    assert first.status_code == 201
    assert second.status_code == 422
    assert db.query(Order).count() == 1
    db.refresh(promo)
    assert promo.used_count == 1


def test_discount_visible_in_list_and_detail(client, product, make_promo, user_headers):
    make_promo('OMNI10')
    created = client.post('/api/v1/orders', json=order_body(product, promo_code='OMNI10'), headers=user_headers).json()

    listed = client.get('/api/v1/users/me/orders', headers=user_headers).json()['items'][0]
    detail = client.get(f'/api/v1/users/me/orders/{created["id"]}', headers=user_headers).json()

    for order in (listed, detail):
        assert (order['discount'], order['promo_code'], order['total']) == (2500, 'OMNI10', 22500)


def test_discount_visible_for_admin(client, product, make_promo, admin_headers):
    make_promo('OMNI10')
    created = client.post('/api/v1/orders', json=order_body(product, promo_code='OMNI10')).json()

    detail = client.get(f'/api/v1/admin/orders/{created["id"]}', headers=admin_headers).json()

    assert (detail['discount'], detail['promo_code']) == (2500, 'OMNI10')


def test_first_order_code_works_once_for_a_customer(client, product, make_promo, user_headers):
    make_promo('WELCOME', discount_type='fixed', value=200, first_order_only=True)
    body = order_body(product, promo_code='WELCOME')

    first = client.post('/api/v1/orders', json=body, headers=user_headers)
    second = client.post('/api/v1/orders', json=body, headers=user_headers)

    assert first.status_code == 201 and first.json()['total'] == 24800
    assert second.status_code == 422
    assert 'першого замовлення' in second.json()['detail']


def test_first_order_code_rejected_for_guest(client, product, make_promo):
    make_promo('WELCOME', discount_type='fixed', value=200, first_order_only=True)

    response = client.post('/api/v1/orders', json=order_body(product, promo_code='WELCOME'))

    assert response.status_code == 422


def test_expired_promo_rejected_in_check_and_order(client, product, make_promo):
    make_promo('OLD', expires_at=utc_now() - timedelta(days=1))

    check = client.post('/api/v1/promos/check', json={'code': 'OLD', 'items': cart(product)})
    order = client.post('/api/v1/orders', json=order_body(product, promo_code='OLD'))

    assert check.status_code == order.status_code == 422
    assert 'Термін дії' in check.text


# ---------- seed ----------

def test_seed_creates_three_codes_and_is_idempotent(db):
    seed_promos(db)
    db.commit()
    seed_promos(db)          # повторний запуск нічого не додає
    db.commit()

    codes = {promo.code: promo for promo in db.query(PromoCode)}
    assert sorted(codes) == ['ARCHIVE15', 'OMNI10', 'WELCOME']
    assert codes['ARCHIVE15'].is_active is False
    assert (codes['WELCOME'].discount_type, codes['WELCOME'].value, codes['WELCOME'].min_total) == ('fixed', 200, 2000)
    assert codes['WELCOME'].first_order_only is True
