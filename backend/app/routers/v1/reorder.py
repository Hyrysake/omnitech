"""Повторне замовлення: POST /api/v1/orders/{id}/reorder."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, Id
from app.schemas.common import error_responses
from app.schemas.reorder import ReorderOut
from app.services import orders as orders_service
from app.services import reorder as reorder_service

router = APIRouter(tags=['Замовлення'])


@router.post('/orders/{order_id}/reorder', response_model=ReorderOut,
             summary='Повторити замовлення (за сьогоднішніми цінами)', responses=error_responses(401, 404, 422))
def reorder(order_id: Id, user: CurrentUser, db: DbSession):
    """Нічого не створює: повертає рядки для кошика й позначку, чи змінилися ціни."""
    order = orders_service.get_user_order(db, user, order_id)      # чуже замовлення = 404
    return reorder_service.build_reorder(order)
