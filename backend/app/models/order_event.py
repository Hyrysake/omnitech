"""Історія статусів замовлення (таблиця order_status_events) для стрічки відстеження.

Поле orders.status зберігає лише ПОТОЧНИЙ статус. Щоб показати покупцеві, коли і що саме відбувалось із
замовленням, кожна зміна статусу дописується окремим рядком (журнал, який лише росте).
"""

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import NO_ID_REUSE, Base, CreatedAtMixin


class OrderStatusEvent(CreatedAtMixin, Base):
    """Один запис журналу: замовлення стало таким-то зі статусом status.

    CASCADE: видалили замовлення — його історія нікому не потрібна, тож зникає разом із ним.
    status — рядок зі значенням OrderStatus; CHECK не дає записати вигаданий статус навіть помилковим кодом.
    Складений індекс (order_id, id): історія одного замовлення читається за порядком запису без сортування.
    """

    __tablename__ = 'order_status_events'
    __table_args__ = (
        CheckConstraint("status IN ('new', 'processing', 'shipped', 'completed', 'cancelled')",
                        name='ck_order_status_events_status'),
        Index('ix_order_status_events_order_id_id', 'order_id', 'id'),
        NO_ID_REUSE,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id', ondelete='CASCADE'))
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String(200), default='')
