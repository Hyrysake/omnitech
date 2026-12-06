"""Сповіщення користувача: список, лічильник непрочитаних, «прочитано», видалення. Усе лише для тих, хто увійшов."""

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession, Id, Pagination
from app.schemas.common import Page, error_responses
from app.schemas.notification import NotificationOut, ReadAllOut, UnreadCountOut
from app.services import notifications as notifications_service

router = APIRouter(prefix='/notifications', tags=['Сповіщення'], responses=error_responses(401))


@router.get('', response_model=Page[NotificationOut], summary='Мої сповіщення (нові спершу)',
            responses=error_responses(422))
def list_notifications(user: CurrentUser, db: DbSession, pagination: Pagination,
                       unread: Annotated[bool, Query(description='true: лише непрочитані')] = False):
    return notifications_service.list_notifications(db, user, pagination, unread)


# Адреси з постійним словом (unread-count, read-all) оголошені до тих, де в адресі номер: так порядок
# ніколи не спричинить плутанини, навіть якщо хтось пізніше додасть GET /{notification_id}
@router.get('/unread-count', response_model=UnreadCountOut, summary='Скільки сповіщень не прочитано')
def unread_count(user: CurrentUser, db: DbSession):
    return {'count': notifications_service.unread_count(db, user)}


@router.post('/read-all', response_model=ReadAllOut, summary='Позначити всі прочитаними')
def read_all(user: CurrentUser, db: DbSession):
    return {'updated': notifications_service.mark_all_read(db, user)}


@router.post('/{notification_id}/read', response_model=NotificationOut, summary='Позначити одне прочитаним',
             responses=error_responses(404))
def read_one(notification_id: Id, user: CurrentUser, db: DbSession):
    return notifications_service.mark_read(db, user, notification_id)


@router.delete('/{notification_id}', status_code=status.HTTP_204_NO_CONTENT, summary='Видалити сповіщення',
               responses=error_responses(404))
def delete_one(notification_id: Id, user: CurrentUser, db: DbSession):
    notifications_service.delete_notification(db, user, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
