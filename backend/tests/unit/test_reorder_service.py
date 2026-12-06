"""Unit тести services/reorder.py: рахує повторне замовлення без HTTP."""

from app.models import Order, OrderItem
from app.schemas.order import MAX_QUANTITY
from app.services.reorder import build_reorder


def make_order(db, rows):
    """rows: список (товар, кількість, ціна на момент покупки)."""
    order = Order(user_id=None, customer_name='Олена Коваль', phone='+380501234567', email='olena@example.com',
                  address='м. Луцьк, вул. Лесі Українки, 12', total=1,
                  items=[OrderItem(product_id=product.id, quantity=quantity, price=price)
                         for product, quantity, price in rows])
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def test_build_reorder_with_unchanged_price(db, product):
    order = make_order(db, [(product, 2, product.price)])

    result = build_reorder(order)

    assert result['items'] == [{'product_id': product.id, 'quantity': 2}]
    assert (result['total'], result['previous_total'], result['price_changed']) == (50000, 50000, False)


def test_build_reorder_caps_quantity(db, product):
    # У базі кількість може бути й більшою (обмеження лише quantity > 0), а кошик приймає не більше MAX_QUANTITY
    order = make_order(db, [(product, MAX_QUANTITY + 20, product.price)])

    result = build_reorder(order)

    assert result['items'][0]['quantity'] == MAX_QUANTITY
    assert result['lines'][0]['line_total'] == product.price * MAX_QUANTITY


def test_build_reorder_sums_several_lines_with_one_changed(db, make_product):
    first, second = make_product(name='Перший', price=100), make_product(name='Другий', price=200)
    order = make_order(db, [(first, 2, 100), (second, 1, 150)])      # другий товар раніше коштував 150

    result = build_reorder(order)

    assert (result['total'], result['previous_total']) == (400, 350)
    assert result['price_changed'] is True
