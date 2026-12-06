"""Сповіщення користувача всередині сайту (таблиця notifications)."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import NO_ID_REUSE, Base, CreatedAtMixin


class Notification(CreatedAtMixin, Base):
    """Одне сповіщення: заголовок, короткий текст і (за потреби) посилання на замовлення.

    user_id CASCADE: видалили акаунт — його сповіщення зникають разом із ним.
    order_id SET NULL: замовлення видалили, а сповіщення лишається в списку, лише без посилання.
    Індекс (user_id, is_read): число непрочитаних рахується для кожної сторінки сайту, тож запит має бути швидким.
    """

    __tablename__ = 'notifications'
    __table_args__ = (
        CheckConstraint("kind IN ('order_created', 'order_status_changed', 'system')", name='ck_notifications_kind'),
        Index('ix_notifications_user_id_is_read', 'user_id', 'is_read'),
        NO_ID_REUSE,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(String(300), default='')
    order_id: Mapped[int | None] = mapped_column(ForeignKey('orders.id', ondelete='SET NULL'))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
