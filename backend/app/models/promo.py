"""Промокоди: таблиця promo_codes і таблиця order_promos (який код застосовано до якого замовлення)."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import NO_ID_REUSE, Base, CreatedAtMixin


class PromoCode(CreatedAtMixin, Base):
    """Промокод. Код зберігається ВЕЛИКИМИ літерами, тому пошук не залежить від регістру (omni10 = OMNI10).

    CHECK-обмеження повторюють правила API на рівні самої бази: навіть якщо хтось запише дані в обхід API,
    знижка не стане від'ємною, а відсоток — більшим за 90.
    """

    __tablename__ = 'promo_codes'
    __table_args__ = (
        CheckConstraint("discount_type IN ('percent', 'fixed')", name='ck_promo_codes_type'),
        CheckConstraint('value > 0', name='ck_promo_codes_value'),
        CheckConstraint('min_total >= 0', name='ck_promo_codes_min_total'),
        CheckConstraint('max_uses IS NULL OR max_uses > 0', name='ck_promo_codes_max_uses'),
        NO_ID_REUSE,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    discount_type: Mapped[str] = mapped_column(String(10))       # 'percent' (відсотки) або 'fixed' (гривні)
    value: Mapped[int]                                           # 1-90 для відсотків, 1-100000 для гривень
    min_total: Mapped[int] = mapped_column(default=0)            # мінімальна сума замовлення до знижки, грн
    max_uses: Mapped[int | None] = mapped_column(default=None)   # NULL = без обмеження
    used_count: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)   # UTC без часового поясу, як усе в проєкті
    is_active: Mapped[bool] = mapped_column(default=True)
    first_order_only: Mapped[bool] = mapped_column(default=False)
    description: Mapped[str] = mapped_column(String(200), default='')


class OrderPromo(CreatedAtMixin, Base):
    """Застосування коду до замовлення. UNIQUE(order_id): до одного замовлення лише один код.

    promo_id: SET NULL. Видалили код з адмінки, а замовлення зберегло знижку: рядок лишається,
    бо в ньому є копія коду (code) і розмір знижки (discount) на момент покупки.
    """

    __tablename__ = 'order_promos'
    __table_args__ = (CheckConstraint('discount >= 0', name='ck_order_promos_discount'), NO_ID_REUSE)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id', ondelete='CASCADE'), unique=True)
    promo_id: Mapped[int | None] = mapped_column(ForeignKey('promo_codes.id', ondelete='SET NULL'), index=True)
    code: Mapped[str] = mapped_column(String(40))
    discount: Mapped[int]
