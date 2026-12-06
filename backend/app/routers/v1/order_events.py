"""Стрічка відстеження замовлення: історія статусів (для покупця і для адміністратора)."""

from fastapi import APIRouter

from app.api.deps import AdminUser, CurrentUser, DbSession, Id
from app.schemas.common import error_responses
from app.schemas.order_event import OrderEventOut
from app.services import order_events as events_service
from app.services import orders as orders_service

router = APIRouter(tags=['Замовлення'])


@router.get('/users/me/orders/{order_id}/events', response_model=list[OrderEventOut],
            summary='Історія статусів мого замовлення', responses=error_responses(401, 404))
def my_order_events(order_id: Id, user: CurrentUser, db: DbSession):
    """Спершу перевіряємо, що замовлення моє (get_user_order дає 404 для чужого), і лише потім читаємо історію."""
    order = orders_service.get_user_order(db, user, order_id)
    return events_service.list_events(db, order)


@router.get('/admin/orders/{order_id}/events', response_model=list[OrderEventOut],
            summary='Історія статусів будь-якого замовлення', responses=error_responses(401, 403, 404))
def order_events_for_admin(order_id: Id, admin: AdminUser, db: DbSession):
    order = orders_service.get_order(db, order_id)
    return events_service.list_events(db, order)
