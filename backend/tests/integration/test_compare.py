"""Integration тести GET /api/v1/products/compare (Станіслав, лабораторна 09)."""

import pytest

from app.models import Review


def add_reviews(db, product, ratings):
    for rating in ratings:
        db.add(Review(product_id=product.id, user_id=None, author_name='Гість', rating=rating, text='Відгук'))
    db.commit()


def compare(client, ids):
    return client.get('/api/v1/products/compare', params={'ids': ids})


def rows_by_key(response):
    return {row['key']: row for row in response.json()['rows']}


def test_compare_is_not_swallowed_by_product_id_route(client):
    # Регресія: якщо recommendations підключити ПІСЛЯ products, «compare» вважатиметься номером товару
    response = client.get('/api/v1/products/compare?ids=1,2')

    assert response.status_code == 200
    assert 'products' in response.json()


@pytest.mark.parametrize('count', [2, 3, 4])
def test_compare_accepts_two_to_four_products(client, make_product, count):
    products = [make_product(name=f'Товар {number}', price=1000 + number) for number in range(count)]

    response = compare(client, ','.join(str(item.id) for item in products))

    assert response.status_code == 200
    assert len(response.json()['products']) == count
    assert response.json()['missing'] == []


def test_compare_keeps_order_of_ids(client, make_product):
    first, second, third = make_product(), make_product(), make_product()

    response = compare(client, f'{third.id},{first.id},{second.id}')

    assert [item['id'] for item in response.json()['products']] == [third.id, first.id, second.id]


def test_compare_tolerates_spaces(client, make_product):
    first, second = make_product(), make_product()

    response = compare(client, f' {first.id} , {second.id} ')

    assert response.status_code == 200
    assert len(response.json()['products']) == 2


@pytest.mark.parametrize('ids, message', [
    ('1', 'Потрібно 2-4 товари.'),
    ('', 'Потрібно 2-4 товари.'),
    ('1,2,3,4,5', 'Потрібно 2-4 товари.'),
    ('1,1', 'Номери мають бути різними.'),
    ('1,2,1', 'Номери мають бути різними.'),
    ('1,abc', 'Номери мають бути цілими додатними числами.'),
    ('1,0', 'Номери мають бути цілими додатними числами.'),
    ('1,-5', 'Номери мають бути цілими додатними числами.'),
    ('1,2147483648', 'Номери мають бути цілими додатними числами.'),
    ('1,2.5', 'Номери мають бути цілими додатними числами.'),
    ('1,2,', 'Номери мають бути цілими додатними числами.'),
])
def test_compare_rejects_bad_ids(client, ids, message):
    response = compare(client, ids)

    assert response.status_code == 422
    assert response.json()['errors'] == [{'field': 'ids', 'message': message}]


def test_compare_requires_ids_parameter(client):
    response = client.get('/api/v1/products/compare')

    assert response.status_code == 422
    assert response.json()['errors'][0]['field'] == 'ids'


def test_compare_accepts_largest_allowed_id_as_missing(client, make_product):
    real = make_product()

    response = compare(client, f'{real.id},2147483647')

    assert response.status_code == 200
    assert response.json()['missing'] == [2147483647]


def test_compare_reports_missing_ids(client, make_product):
    first, second = make_product(), make_product()

    response = compare(client, f'{first.id},99999,{second.id}')

    body = response.json()
    assert response.status_code == 200
    assert [item['id'] for item in body['products']] == [first.id, second.id]
    assert body['missing'] == [99999]


def test_compare_all_missing_gives_empty_products(client):
    response = compare(client, '98,99')

    body = response.json()
    assert response.status_code == 200
    assert body['products'] == []
    assert body['missing'] == [98, 99]
    assert all(row['values'] == [] and row['best'] is None for row in body['rows'])


def test_compare_single_found_product_has_no_best(client, make_product):
    only = make_product(price=500)

    response = compare(client, f'{only.id},99999')

    assert all(row['best'] is None for row in response.json()['rows'])


def test_compare_is_public_and_has_full_product_shape(client, make_product):
    first, second = make_product(), make_product()

    body = compare(client, f'{first.id},{second.id}').json()

    assert body['products'][0]['category']['name'] == 'Ноутбуки'
    assert body['products'][0]['rating'] == {'average': None, 'count': 0}


def test_compare_rows_keys_and_labels(client, make_product):
    first, second = make_product(), make_product()

    rows = compare(client, f'{first.id},{second.id}').json()['rows']

    assert [(row['key'], row['label']) for row in rows] == [
        ('price', 'Ціна, грн'),
        ('rating', 'Середня оцінка'),
        ('reviews', 'Кількість відгуків'),
        ('category', 'Категорія'),
        ('featured', 'Популярний'),
    ]


def test_compare_marks_best_price_rating_and_reviews(client, db, make_product):
    cheap = make_product(name='Дешевий', price=1000)
    dear = make_product(name='Дорогий', price=3000)
    add_reviews(db, cheap, [3, 4])
    add_reviews(db, dear, [5, 5, 5])

    rows = rows_by_key(compare(client, f'{cheap.id},{dear.id}'))

    assert rows['price']['values'] == [1000, 3000]
    assert rows['price']['best'] == 0
    assert rows['rating']['values'] == [3.5, 5.0]
    assert rows['rating']['best'] == 1
    assert rows['reviews']['best'] == 1
    assert rows['category']['best'] is None


def test_compare_price_tie_picks_first(client, make_product):
    first, second = make_product(price=2000), make_product(price=2000)

    rows = rows_by_key(compare(client, f'{second.id},{first.id}'))

    assert rows['price']['best'] == 0


def test_compare_rating_ignores_products_without_reviews(client, db, make_product):
    unrated = make_product()
    rated = make_product()
    add_reviews(db, rated, [2])

    rows = rows_by_key(compare(client, f'{unrated.id},{rated.id}'))

    assert rows['rating']['values'] == [None, 2.0]
    assert rows['rating']['best'] == 1


def test_compare_without_any_reviews_has_no_best_rating_or_reviews(client, make_product):
    first, second = make_product(), make_product()

    rows = rows_by_key(compare(client, f'{first.id},{second.id}'))

    assert rows['rating']['best'] is None
    assert rows['reviews']['best'] is None


def test_compare_featured_row_is_boolean(client, make_product):
    plain = make_product(is_featured=False)
    popular = make_product(is_featured=True)

    rows = rows_by_key(compare(client, f'{plain.id},{popular.id}'))

    assert rows['featured']['values'] == [False, True]
