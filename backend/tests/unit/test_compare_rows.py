"""Unit тести порівняння (Станіслав): розбір списку номерів і вибір найкращого значення."""

import pytest

from app.core.errors import UnprocessableError
from app.schemas.catalog import ProductOutV2
from app.services import recommendations


def fake_product(product_id, price, average=None, count=0, featured=False, category='Ноутбуки'):
    """Мінімальний товар API v2 для перевірки рядків без бази даних."""
    return ProductOutV2.model_validate({
        'id': product_id, 'name': f'Товар {product_id}', 'description': '', 'price': price, 'image_url': '',
        'is_featured': featured, 'created_at': '2026-01-01T00:00:00',
        'category': {'id': 1, 'name': category}, 'rating': {'average': average, 'count': count},
    })


def row(rows, key):
    return next(item for item in rows if item['key'] == key)


# ---------- parse_ids ----------

@pytest.mark.parametrize('raw, expected', [
    ('1,2', [1, 2]),
    (' 3 , 1 ,2', [3, 1, 2]),
    ('10,20,30,40', [10, 20, 30, 40]),
    ('2147483647,1', [2147483647, 1]),
])
def test_parse_ids_accepts_valid_lists(raw, expected):
    assert recommendations.parse_ids(raw) == expected


@pytest.mark.parametrize('raw, message', [
    ('', 'Потрібно 2-4 товари.'),
    ('5', 'Потрібно 2-4 товари.'),
    ('1,2,3,4,5', 'Потрібно 2-4 товари.'),
    ('4,4', 'Номери мають бути різними.'),
    ('1,x', 'Номери мають бути цілими додатними числами.'),
    ('1,٣', 'Номери мають бути цілими додатними числами.'),      # арабська цифра: isdigit() її пропустив би
    ('0,1', 'Номери мають бути цілими додатними числами.'),
    ('1, ,2', 'Номери мають бути цілими додатними числами.'),
])
def test_parse_ids_rejects_invalid_lists(raw, message):
    with pytest.raises(UnprocessableError) as error:
        recommendations.parse_ids(raw)

    assert error.value.detail == message
    assert error.value.field == 'ids'


# ---------- build_rows ----------

def test_lowest_price_wins_and_tie_goes_to_first():
    rows = recommendations.build_rows([fake_product(1, 500), fake_product(2, 300), fake_product(3, 300)])

    assert row(rows, 'price')['best'] == 1


def test_highest_rating_wins_and_none_is_ignored():
    rows = recommendations.build_rows([fake_product(1, 1, average=None), fake_product(2, 1, average=4.0, count=1),
                                       fake_product(3, 1, average=4.5, count=2)])

    assert row(rows, 'rating')['best'] == 2


def test_most_reviews_wins_but_zero_everywhere_has_no_best():
    with_reviews = recommendations.build_rows([fake_product(1, 1, count=2), fake_product(2, 1, count=7)])
    without = recommendations.build_rows([fake_product(1, 1), fake_product(2, 1)])

    assert row(with_reviews, 'reviews')['best'] == 1
    assert row(without, 'reviews')['best'] is None


def test_single_product_has_no_best_anywhere():
    rows = recommendations.build_rows([fake_product(1, 500, average=5.0, count=3)])

    assert [item['best'] for item in rows] == [None] * 5


def test_empty_list_gives_rows_with_empty_values():
    rows = recommendations.build_rows([])

    assert len(rows) == 5
    assert all(item['values'] == [] and item['best'] is None for item in rows)
