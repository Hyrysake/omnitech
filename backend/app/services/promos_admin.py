"""Адміністрування промокодів: список, створення, зміна, видалення."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.db.pagination import PageParams, paginate
from app.models.promo import PromoCode
from app.schemas.promo import MAX_FIXED, MAX_PERCENT, PromoCreate, PromoUpdate
from app.services.promos import normalize_code


def _to_naive_utc(value: datetime | None) -> datetime | None:
    """У базі дати без часового поясу (UTC). Якщо клієнт надіслав пояс (2026-12-01T00:00:00+02:00), переводимо в UTC."""
    if value is not None and value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def _check_value(discount_type: str, value: int) -> None:
    """Межі залежать від типу, тому одним обмеженням у схемі їх не записати: перевіряємо тут."""
    if discount_type == 'percent' and value > MAX_PERCENT:
        raise UnprocessableError(f'Відсоток має бути від 1 до {MAX_PERCENT}.', field='value')
    if discount_type == 'fixed' and value > MAX_FIXED:
        raise UnprocessableError(f'Знижка має бути від 1 до {MAX_FIXED} грн.', field='value')


def list_promos(db: Session, params: PageParams) -> dict:
    """Нові спершу."""
    statement = select(PromoCode).order_by(PromoCode.created_at.desc(), PromoCode.id.desc())
    return paginate(db, statement, params)


def get_promo(db: Session, promo_id: int) -> PromoCode:
    promo = db.get(PromoCode, promo_id)
    if promo is None:
        raise NotFoundError('Промокод не знайдено.')
    return promo


def create_promo(db: Session, data: PromoCreate) -> PromoCode:
    _check_value(data.discount_type, data.value)
    code = normalize_code(data.code)
    # Код унікальний без урахування регістру: у базі він завжди великими, тож порівнюємо з великими
    if db.scalar(select(PromoCode.id).where(PromoCode.code == code)) is not None:
        raise ConflictError('Такий промокод уже існує.', field='code')
    promo = PromoCode(**data.model_dump(exclude={'code', 'expires_at'}), code=code,
                      expires_at=_to_naive_utc(data.expires_at))
    db.add(promo)
    db.commit()
    db.refresh(promo)
    return promo


def update_promo(db: Session, promo_id: int, data: PromoUpdate) -> PromoCode:
    """PATCH: змінюємо лише надіслані поля. null для max_uses / expires_at означає «без обмеження»."""
    promo = get_promo(db, promo_id)
    sent = data.model_fields_set
    for name in ('is_active', 'description', 'min_total'):
        if name in sent and getattr(data, name) is not None:      # для цих полів null не має сенсу, ігноруємо
            setattr(promo, name, getattr(data, name))
    if 'max_uses' in sent:
        promo.max_uses = data.max_uses
    if 'expires_at' in sent:
        promo.expires_at = _to_naive_utc(data.expires_at)
    db.commit()
    db.refresh(promo)
    return promo


def delete_promo(db: Session, promo_id: int) -> None:
    """Старі замовлення не страждають: у order_promos promo_id стає NULL, а код і знижка лишаються."""
    db.delete(get_promo(db, promo_id))
    db.commit()
