"""Адміністрування: промокоди."""

from fastapi import APIRouter, Response, status

from app.api.deps import AdminUser, DbSession, Id, Pagination
from app.schemas.common import Page, error_responses
from app.schemas.promo import PromoCreate, PromoOut, PromoUpdate
from app.services import promos_admin

router = APIRouter(prefix='/admin/promos', tags=['Адміністрування'], responses=error_responses(401, 403))


@router.get('', response_model=Page[PromoOut], summary='Усі промокоди (нові спершу)', responses=error_responses(422))
def list_promos(admin: AdminUser, db: DbSession, pagination: Pagination):
    return promos_admin.list_promos(db, pagination)


@router.post('', response_model=PromoOut, status_code=status.HTTP_201_CREATED, summary='Створити промокод',
             responses=error_responses(409, 422))
def create_promo(data: PromoCreate, admin: AdminUser, db: DbSession):
    return promos_admin.create_promo(db, data)


@router.patch('/{promo_id}', response_model=PromoOut,
              summary='Змінити промокод (код, тип і розмір знижки не змінюються)', responses=error_responses(404, 422))
def update_promo(promo_id: Id, data: PromoUpdate, admin: AdminUser, db: DbSession):
    return promos_admin.update_promo(db, promo_id, data)


@router.delete('/{promo_id}', status_code=status.HTTP_204_NO_CONTENT,
               summary='Видалити промокод (замовлення лишаються)', responses=error_responses(404))
def delete_promo(promo_id: Id, admin: AdminUser, db: DbSession):
    promos_admin.delete_promo(db, promo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
