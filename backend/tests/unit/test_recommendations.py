"""Unit тести схожих товарів (Станіслав): межі діапазону ціни й правила відбору."""

import pytest

from app.core.config import settings
from app.services import catalog as catalog_service
from app.services import recommendations


# ---------- Межі діапазону ----------

@pytest.mark.parametrize('price, percent, expected', [
    (1000, 30, (700, 1300)),        # рівно -30 % і +30 %
    (999, 30, (700, 1298)),         # 0.7 * 999 = 699.3: 699 уже поза діапазоном, 700 ще ні
    (100, 5, (95, 105)),
    (1, 30, (1, 1)),                # дуже дешевий товар: діапазон не стає від'ємним
    (50000, 100, (0, 100000)),      # 100 % = від нуля до подвійної ціни
])
def test_price_bounds_uses_integer_math(price, percent, expected):
    assert recommendations.price_bounds(price, percent) == expected


def test_price_bounds_include_both_edges_but_not_the_next_hryvnia():
    low, high = recommendations.price_bounds(1000, 30)

    assert low <= 700 and high >= 1300             # межі входять
    assert not low <= 699 and not high >= 1301     # а наступна гривня вже ні


# ---------- Відбір ----------

def test_similar_passes_setting_to_price_bounds(db, make_product, monkeypatch):
    # Arrange: підміняємо price_bounds і дивимось, який відсоток їй передали
    seen = []
    real = recommendations.price_bounds

    def spy(price, percent):
        seen.append(percent)
        return real(price, percent)

    monkeypatch.setattr(recommendations, 'price_bounds', spy)
    monkeypatch.setattr(settings, 'similar_price_range_percent', 10)
    base = make_product(price=1000)

    # Act
    recommendations.similar_products(db, base.id, 6)

    # Assert
    assert seen == [10]


def test_similar_keeps_closest_first_even_when_range_is_narrow(db, make_product, monkeypatch):
    monkeypatch.setattr(settings, 'similar_price_range_percent', 5)
    base = make_product(price=1000)
    inside = make_product(price=1040)
    outside = make_product(price=1500)

    result = recommendations.similar_products(db, base.id, 6)

    assert [item.id for item in result] == [inside.id, outside.id]


def test_similar_never_returns_the_product_itself(db, make_product):
    base = make_product(price=1000)
    make_product(price=1000)

    result = recommendations.similar_products(db, base.id, 12)

    assert base.id not in [item.id for item in result]


def test_similar_loads_ratings_with_one_query(db, make_product, monkeypatch):
    # Рейтинги всього результату мають прийти одним викликом, а не по запиту на товар
    calls = []
    real = catalog_service.rating_summary

    def spy(session, ids):
        calls.append(list(ids))
        return real(session, ids)

    monkeypatch.setattr(catalog_service, 'rating_summary', spy)
    base = make_product(price=1000)
    for _ in range(4):
        make_product(price=1000)

    result = recommendations.similar_products(db, base.id, 6)

    assert len(result) == 4
    assert len(calls) == 1
    assert sorted(calls[0]) == sorted(item.id for item in result)
