"""Повторне замовлення: рядки старого замовлення за сьогоднішніми цінами.

Нове замовлення тут НЕ створюється. Кошик живе в браузері, тому сервер лише віддає, що туди покласти,
і чесно показує, чи змінилися ціни. Товар із замовленого видалити не можна (ON DELETE RESTRICT),
тож випадку «товару вже немає» немає.
"""

from app.models import Order
from app.schemas.order import MAX_QUANTITY


def build_reorder(order: Order) -> dict:
    lines = []
    for item in order.items:
        quantity = min(item.quantity, MAX_QUANTITY)      # кошик приймає не більше MAX_QUANTITY штук
        current_price = item.product.price
        lines.append({
            'product': item.product,
            'quantity': quantity,
            'line_total': current_price * quantity,
            'old_price': item.price,
            'price_changed': current_price != item.price,
        })
    return {
        'order_id': order.id,
        'items': [{'product_id': line['product'].id, 'quantity': line['quantity']} for line in lines],
        'lines': lines,
        'total': sum(line['line_total'] for line in lines),
        'previous_total': sum(line['old_price'] * line['quantity'] for line in lines),
        'price_changed': any(line['price_changed'] for line in lines),
    }
