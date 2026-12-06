"""Integration тести GET /api/v1/products/{id}/similar (Станіслав, лабораторна 09)."""

import pytest

from app.models import Review


def add_reviews(db, product, ratings):
    """Додає демонстраційні відгуки (без автора), по одному на кожну оцінку зі списку."""
    for rating in ratings:
        db.add(Review(product_id=product.id, user_id=None, author_name='Гість', rating=rating, text='Відгук'))
    db.commit()


def ids_of(response):
    return [item['id'] for item in response.json()]


def test_similar_returns_same_category_without_itself(client, make_product, make_category):
    # Arrange: два товари тієї ж категорії й один з іншої
    base = make_product(name='Базовий', price=1000)
    close = make_product(name='Близький', price=1100)
    other_category = make_category(name='Смартфони')
    make_product(name='Чужий', price=1000, category_id=other_category.id)

    # Act
    response = client.get(f'/api/v1/products/{base.id}/similar')

    # Assert
    assert response.status_code == 200
    assert ids_of(response) == [close.id]


def test_similar_is_ordered_by_price_distance_then_id(client, make_product):
    base = make_product(price=1000)
    up = make_product(price=1100)          # різниця 100, id менший
    down = make_product(price=900)         # різниця 100, id більший
    far = make_product(price=1250)         # різниця 250

    response = client.get(f'/api/v1/products/{base.id}/similar')

    assert ids_of(response) == [up.id, down.id, far.id]


def test_similar_fills_up_with_closest_outside_the_range(client, make_product):
    base = make_product(price=1000)
    inside = make_product(price=1200)
    near_outside = make_product(price=3000)
    far_outside = make_product(price=5000)

    response = client.get(f'/api/v1/products/{base.id}/similar?limit=3')

    # у діапазоні лише один товар, решту добрано найближчими за ціною
    assert ids_of(response) == [inside.id, near_outside.id, far_outside.id]


@pytest.mark.parametrize('limit, expected', [(1, 1), (2, 2), (5, 5), (12, 5)])
def test_similar_respects_limit(client, make_product, limit, expected):
    base = make_product(price=1000)
    for step in range(5):
        make_product(price=1000 + 10 * (step + 1))

    response = client.get(f'/api/v1/products/{base.id}/similar?limit={limit}')

    assert len(response.json()) == expected


def test_similar_default_limit_is_six(client, make_product):
    base = make_product(price=1000)
    for _ in range(8):
        make_product(price=1000)

    response = client.get(f'/api/v1/products/{base.id}/similar')

    assert len(response.json()) == 6


def test_similar_lonely_product_gives_empty_list(client, product):
    response = client.get(f'/api/v1/products/{product.id}/similar')

    assert response.status_code == 200
    assert response.json() == []


def test_similar_unknown_product_returns_404(client):
    response = client.get('/api/v1/products/99999/similar')

    assert response.status_code == 404
    assert response.json()['detail'] == 'Товар не знайдено.'


@pytest.mark.parametrize('limit', ['0', '13', '-1', 'abc', ''])
def test_similar_rejects_bad_limit(client, product, limit):
    response = client.get(f'/api/v1/products/{product.id}/similar?limit={limit}')

    assert response.status_code == 422
    assert response.json()['errors'][0]['field'] == 'limit'


@pytest.mark.parametrize('product_id', ['0', 'abc', '2147483648'])
def test_similar_rejects_bad_product_id(client, product_id):
    response = client.get(f'/api/v1/products/{product_id}/similar')

    assert response.status_code == 422


def test_similar_is_public(client, make_product):
    # без заголовка Authorization: покупцю не треба входити, щоб побачити схожі товари
    base = make_product(price=1000)
    make_product(price=1010)

    response = client.get(f'/api/v1/products/{base.id}/similar')

    assert response.status_code == 200


def test_similar_items_have_category_and_rating(client, db, make_product):
    base = make_product(price=1000)
    rated = make_product(name='З відгуками', price=1100)
    plain = make_product(name='Без відгуків', price=1200)
    add_reviews(db, rated, [5, 4])

    items = {item['id']: item for item in client.get(f'/api/v1/products/{base.id}/similar').json()}

    assert items[rated.id]['rating'] == {'average': 4.5, 'count': 2}
    assert items[plain.id]['rating'] == {'average': None, 'count': 0}
    assert items[plain.id]['category']['name'] == 'Ноутбуки'
