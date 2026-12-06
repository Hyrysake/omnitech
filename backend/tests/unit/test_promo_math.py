"""Unit тести правил промокодів (services/promos.py): арифметика знижки, перевірка коду, запис використання.

Арифметика (calculate_discount) працює без бази. Решта функцій ходить у тимчасову базу з fixture db,
але HTTP тут немає: перевіряємо саме правила, а не адреси API.
"""

from datetime import timedelta

import pytest

from app.core.errors import UnprocessableError
from app.models import Order
from app.models.promo import OrderPromo, PromoCode
from app.services import promos
from app.services.orders import order_total


@pytest.fixture
def make_promo(db):
    """Фабрика кодів: тест вказує лише те, що для нього важливо."""
    def _make(code='OMNI10', **changes):
        fields = {'discount_type': 'percent', 'value': 10, 'min_total': 0}
        fields.update(changes)
        promo = PromoCode(code=code, **fields)
        db.add(promo)
        db.commit()
        return promo
    return _make


def make_order(db, user=None, total=1000):
    order = Order(user_id=user.id if user else None, customer_name='Олена Коваль', phone='+380501234567',
                  email='olena@example.com', address='м. Луцьк, вул. Лесі Українки, 12', total=total)
    db.add(order)
    db.commit()
    return order


# ---------- calculate_discount: чиста арифметика ----------

@pytest.mark.parametrize('discount_type, value, subtotal, expected', [
    ('percent', 10, 4500, 450),     # звичайний випадок
    ('percent', 10, 199, 19),       # 19,9 округлюється ВНИЗ, а не до 20
    ('percent', 10, 5, 0),          # дуже мала сума: знижка нуль
    ('percent', 90, 100, 90),       # найбільший відсоток
    ('fixed', 200, 2000, 200),
    ('fixed', 200, 150, 150),       # фіксована знижка не більша за суму замовлення
    ('fixed', 100, 100, 100),       # рівно на всю суму: замовлення коштуватиме 0
], ids=['percent', 'percent-floor', 'percent-zero', 'percent-90', 'fixed', 'fixed-capped', 'fixed-equals-subtotal'])
def test_calculate_discount(discount_type, value, subtotal, expected):
    assert promos.calculate_discount(discount_type, value, subtotal) == expected


@pytest.mark.parametrize('raw, expected', [
    ('omni10', 'OMNI10'),
    ('  Welcome  ', 'WELCOME'),
    ('', ''),
    (None, ''),
], ids=['lower', 'spaces-and-mixed', 'empty', 'none'])
def test_normalize_code(raw, expected):
    assert promos.normalize_code(raw) == expected


# ---------- quote: перевірка коду ----------

@pytest.mark.parametrize('code', [None, '', '   '], ids=['none', 'empty', 'spaces'])
def test_quote_without_code_returns_none(db, code):
    # Без коду замовлення просто без знижки, це не помилка
    assert promos.quote(db, code, 1000) is None


def test_quote_ignores_letter_case_and_spaces(db, make_promo):
    make_promo('OMNI10')

    result = promos.quote(db, '  omni10 ', 4500)

    assert result == {'code': 'OMNI10', 'discount': 450}


def test_quote_stacks_with_order_total(db, make_promo):
    # Знижка рахується від суми, яку дає order_total (ціна × кількість), а не від ціни одного товару
    make_promo('OMNI10')
    subtotal = order_total([(1500, 1), (250, 2)])      # 2000

    result = promos.quote(db, 'OMNI10', subtotal)

    assert result['discount'] == 200
    assert subtotal - result['discount'] == 1800


@pytest.mark.parametrize('subtotal, ok', [(1999, False), (2000, True), (2001, True)], ids=['below', 'exact', 'above'])
def test_quote_min_total_boundary(db, make_promo, subtotal, ok):
    make_promo('BIG', discount_type='fixed', value=100, min_total=2000)

    if ok:
        assert promos.quote(db, 'BIG', subtotal)['discount'] == 100
    else:
        with pytest.raises(UnprocessableError, match='від 2000 грн'):
            promos.quote(db, 'BIG', subtotal)


@pytest.mark.parametrize('changes, message', [
    ({'is_active': False}, 'не знайдено або він вимкнений'),
    ({'max_uses': 3, 'used_count': 3}, 'максимальну кількість разів'),
], ids=['inactive', 'exhausted'])
def test_quote_rejects_unusable_code(db, make_promo, changes, message):
    make_promo('OMNI10', **changes)

    with pytest.raises(UnprocessableError, match=message) as error:
        promos.quote(db, 'OMNI10', 1000)

    assert error.value.field == 'promo_code'


def test_quote_rejects_unknown_code(db):
    with pytest.raises(UnprocessableError, match='не знайдено'):
        promos.quote(db, 'NOPE', 1000)


def test_quote_custom_field_name(db):
    # Ендпоінт /promos/check просить помилку для поля code, а створення замовлення для promo_code
    with pytest.raises(UnprocessableError) as error:
        promos.quote(db, 'NOPE', 1000, field='code')

    assert error.value.field == 'code'


def test_quote_expiry_boundary(db, make_promo):
    now = promos.utc_now()
    make_promo('OLD', expires_at=now - timedelta(seconds=1))
    make_promo('LIVE', expires_at=now + timedelta(hours=1))

    assert promos.quote(db, 'LIVE', 1000)['discount'] == 100
    with pytest.raises(UnprocessableError, match='Термін дії'):
        promos.quote(db, 'OLD', 1000)


def test_quote_rejects_zero_discount(db, make_promo):
    make_promo('OMNI10')

    with pytest.raises(UnprocessableError, match='дорівнює нулю'):
        promos.quote(db, 'OMNI10', 5)


# ---------- first_order_only ----------

def test_first_order_only_rejects_guest(db, make_promo):
    make_promo('WELCOME', first_order_only=True)

    with pytest.raises(UnprocessableError, match='першого замовлення'):
        promos.quote(db, 'WELCOME', 3000, None)


def test_first_order_only_accepts_new_customer(db, make_promo, user):
    make_promo('WELCOME', first_order_only=True)

    assert promos.quote(db, 'WELCOME', 3000, user)['discount'] == 300


def test_first_order_only_rejects_customer_with_order(db, make_promo, user):
    make_promo('WELCOME', first_order_only=True)
    make_order(db, user)

    with pytest.raises(UnprocessableError, match='першого замовлення'):
        promos.quote(db, 'WELCOME', 3000, user)


# ---------- record і annotate ----------

def test_record_saves_row_and_increments_counter(db, make_promo):
    promo = make_promo('OMNI10')
    order = make_order(db, total=900)

    promos.record(db, order, {'code': 'OMNI10', 'discount': 100})
    db.commit()

    row = db.query(OrderPromo).one()
    assert (row.order_id, row.promo_id, row.code, row.discount) == (order.id, promo.id, 'OMNI10', 100)
    db.refresh(promo)
    assert promo.used_count == 1


def test_record_last_use_goes_to_one_order_only(db, make_promo):
    # Обидва покупці пройшли quote, коли лишалося одне використання. Атомарний UPDATE пропустить тільки першого
    promo = make_promo('LAST', max_uses=1)
    first, second = make_order(db), make_order(db)
    applied = {'code': 'LAST', 'discount': 100}

    promos.record(db, first, applied)
    db.commit()
    with pytest.raises(UnprocessableError, match='максимальну кількість разів'):
        promos.record(db, second, applied)

    db.rollback()                       # так само робить сервер, коли запит завершився помилкою
    db.refresh(promo)
    assert promo.used_count == 1        # лічильник не перевищив max_uses
    assert db.query(OrderPromo).count() == 1     # рядок для другого замовлення теж відкотився


def test_annotate_marks_orders_with_and_without_promo(db, make_promo):
    make_promo('OMNI10')
    with_promo, without = make_order(db), make_order(db)
    promos.record(db, with_promo, {'code': 'OMNI10', 'discount': 100})
    db.commit()

    promos.annotate(db, [with_promo, without])

    assert (with_promo.discount, with_promo.promo_code) == (100, 'OMNI10')
    assert (without.discount, without.promo_code) == (0, None)


def test_annotate_empty_list_does_nothing(db):
    promos.annotate(db, [])
