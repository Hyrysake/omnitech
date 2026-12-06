"""Integration тести адміністрування промокодів: /api/v1/admin/promos (список, створення, зміна, видалення)."""

import pytest

from app.models.promo import OrderPromo, PromoCode

URL = '/api/v1/admin/promos'


def new_promo(**changes):
    body = {'code': 'SPRING20', 'discount_type': 'percent', 'value': 20}
    body.update(changes)
    return body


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


# ---------- доступ ----------

@pytest.mark.parametrize('method, path, body', [
    ('get', URL, None),
    ('post', URL, new_promo()),
    ('patch', f'{URL}/1', {'is_active': False}),
    ('delete', f'{URL}/1', None),
], ids=['list', 'create', 'patch', 'delete'])
def test_guest_gets_401_and_client_gets_403(client, user_headers, method, path, body):
    guest = client.request(method, path, json=body)
    customer = client.request(method, path, json=body, headers=user_headers)

    assert guest.status_code == 401
    assert customer.status_code == 403


# ---------- список ----------

def test_list_is_newest_first_and_paginated(client, admin_headers, make_promo):
    for number in range(3):
        make_promo(f'CODE{number}')

    response = client.get(URL, params={'size': 2}, headers=admin_headers)

    body = response.json()
    assert response.status_code == 200
    assert [item['code'] for item in body['items']] == ['CODE2', 'CODE1']
    assert (body['total'], body['pages']) == (3, 2)


def test_list_bad_page_size_is_422(client, admin_headers):
    assert client.get(URL, params={'size': 51}, headers=admin_headers).status_code == 422


# ---------- створення ----------

def test_create_stores_code_uppercase(client, admin_headers):
    response = client.post(URL, json=new_promo(code='spring_20', min_total=500, max_uses=10,
                                               description='Весняна знижка'), headers=admin_headers)

    body = response.json()
    assert response.status_code == 201
    assert (body['code'], body['value'], body['min_total'], body['max_uses']) == ('SPRING_20', 20, 500, 10)
    assert (body['used_count'], body['is_active'], body['first_order_only']) == (0, True, False)


def test_create_converts_timezone_to_naive_utc(client, admin_headers):
    response = client.post(URL, json=new_promo(expires_at='2030-01-01T12:00:00+02:00'), headers=admin_headers)

    assert response.json()['expires_at'].startswith('2030-01-01T10:00:00')


@pytest.mark.parametrize('existing, again', [('OMNI10', 'OMNI10'), ('OMNI10', 'omni10')], ids=['same', 'other-case'])
def test_duplicate_code_is_409_in_any_case(client, admin_headers, make_promo, existing, again):
    make_promo(existing)

    response = client.post(URL, json=new_promo(code=again), headers=admin_headers)

    assert response.status_code == 409
    assert response.json()['detail'] == 'Такий промокод уже існує.'


@pytest.mark.parametrize('changes', [
    {'discount_type': 'percent', 'value': 91},       # відсоток понад 90
    {'discount_type': 'fixed', 'value': 100001},     # гривні понад 100000
    {'value': 0},
    {'value': -5},
    {'code': 'ab'},                                  # закороткий
    {'code': 'SPRING 20'},                           # пробіл у коді
    {'code': 'Знижка'},                              # не латиниця
    {'discount_type': 'bonus'},
    {'min_total': -1},
    {'max_uses': 0},
], ids=['percent-91', 'fixed-100001', 'zero', 'negative', 'short-code', 'space', 'cyrillic', 'bad-type',
        'negative-min', 'zero-uses'])
def test_create_rejects_invalid_data(client, admin_headers, changes):
    response = client.post(URL, json=new_promo(**changes), headers=admin_headers)

    assert response.status_code == 422


@pytest.mark.parametrize('discount_type, value', [('percent', 90), ('percent', 1), ('fixed', 100000)],
                         ids=['percent-max', 'percent-min', 'fixed-max'])
def test_create_accepts_boundary_values(client, admin_headers, discount_type, value):
    response = client.post(URL, json=new_promo(discount_type=discount_type, value=value), headers=admin_headers)

    assert response.status_code == 201


# ---------- зміна ----------

def test_patch_toggles_and_edits_allowed_fields(client, admin_headers, make_promo):
    promo = make_promo('OMNI10', max_uses=5)

    response = client.patch(f'{URL}/{promo.id}', headers=admin_headers,
                            json={'is_active': False, 'description': 'Пауза', 'min_total': 300})

    body = response.json()
    assert response.status_code == 200
    assert (body['is_active'], body['description'], body['min_total'], body['max_uses']) == (False, 'Пауза', 300, 5)


def test_patch_null_removes_limits(client, admin_headers, make_promo):
    promo = make_promo('OMNI10', max_uses=5)

    body = client.patch(f'{URL}/{promo.id}', json={'max_uses': None, 'expires_at': None}, headers=admin_headers).json()

    assert (body['max_uses'], body['expires_at']) == (None, None)


@pytest.mark.parametrize('field, value', [('code', 'OTHER'), ('value', 50), ('discount_type', 'fixed'),
                                          ('used_count', 0)])
def test_patch_cannot_change_code_type_or_value(client, admin_headers, make_promo, field, value):
    promo = make_promo('OMNI10')

    response = client.patch(f'{URL}/{promo.id}', json={field: value}, headers=admin_headers)

    assert response.status_code == 422


def test_patch_unknown_is_404(client, admin_headers):
    assert client.patch(f'{URL}/999', json={'is_active': False}, headers=admin_headers).status_code == 404


@pytest.mark.parametrize('promo_id', [0, 'abc', 99999999999], ids=['zero', 'text', 'huge'])
def test_invalid_id_is_422(client, admin_headers, promo_id):
    assert client.delete(f'{URL}/{promo_id}', headers=admin_headers).status_code == 422


# ---------- видалення ----------

def test_delete_keeps_order_history(client, db, product, make_promo, admin_headers):
    promo = make_promo('OMNI10')
    order = client.post('/api/v1/orders', json={
        'items': [{'product_id': product.id, 'quantity': 1}], 'customer_name': 'Олена Коваль',
        'phone': '+380501234567', 'email': 'olena@example.com', 'address': 'м. Луцьк, вул. Лесі Українки, 12',
        'promo_code': 'OMNI10'}).json()

    response = client.delete(f'{URL}/{promo.id}', headers=admin_headers)

    assert response.status_code == 204
    assert db.query(PromoCode).count() == 0
    row = db.query(OrderPromo).one()
    assert (row.promo_id, row.code, row.discount) == (None, 'OMNI10', 2500)     # знижка в замовленні збереглась
    detail = client.get(f'/api/v1/admin/orders/{order["id"]}', headers=admin_headers).json()
    assert (detail['promo_code'], detail['discount']) == ('OMNI10', 2500)


def test_delete_unknown_is_404(client, admin_headers):
    assert client.delete(f'{URL}/999', headers=admin_headers).status_code == 404
