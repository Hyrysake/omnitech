"""Перевірка промокоду в кошику й під час оформлення (POST /api/v1/promos/check)."""

from fastapi import APIRouter

from app.api.deps import DbSession, OptionalUser
from app.schemas.common import error_responses
from app.schemas.promo import PromoCheckIn, PromoCheckOut
from app.services import promo_check

router = APIRouter(prefix='/promos', tags=['Промокоди'])


@router.post('/check', response_model=PromoCheckOut, summary='Перевірити промокод для кошика',
             responses=error_responses(401, 422))
def check_promo(data: PromoCheckIn, user: OptionalUser, db: DbSession):
    """Відкрито й гостям. Токен потрібен лише для кодів «тільки перше замовлення»: сервер дивиться історію покупця."""
    return promo_check.check_cart(db, data, user)
