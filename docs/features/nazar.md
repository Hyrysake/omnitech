# Відстеження замовлення та сповіщення (1-nazar)

**Стрічка відстеження.** На сторінці замовлення (`order.html`) блок «Відстеження замовлення»: Нове → В обробці → Відправлено →
Виконано, у кожного пройденого кроку дата, час і пояснення; скасоване замовлення закінчується червоним кроком «Скасовано».
Кожна зміна статусу дописується в таблицю `order_status_events` (журнал, який лише росте), а для замовлень без записів
(створених до появи функції) стрічка складається з поточного статусу й нічого не записує під час читання.

**Сповіщення.** Дзвіночок у шапці з числом непрочитаних (оновлюється раз на 60 с і одразу після дій на сторінці), сторінка
`notifications.html` (непрочитані виділені, клік відкриває замовлення, «Позначити всі прочитаними», видалення, фільтр, сторінки).
Сповіщення створюються автоматично, коли замовлення оформлено або адмін змінив статус; для гостьових замовлень їх немає.
На користувача зберігається не більше `NOTIFICATIONS_KEEP` (100) останніх.

**Як це зроблено.** Сервіс замовлень лише викликає `events.emit(...)`, а `services/order_events.py` і `services/notifications.py`
самі підписані на події (`register()`), тому `services/orders.py` про них не знає. Помилка в підписнику не ламає замовлення.

| Метод і адреса | Що робить |
|---|---|
| `GET /api/v1/users/me/orders/{id}/events` | історія статусів мого замовлення (чуже: 404) |
| `GET /api/v1/admin/orders/{id}/events` | те саме для будь-якого замовлення (адмін) |
| `GET /api/v1/notifications?unread=&page=&size=` | мої сповіщення, нові спершу |
| `GET /api/v1/notifications/unread-count` | `{"count": N}` для дзвіночка |
| `POST /api/v1/notifications/{id}/read` | прочитано (повтор безпечний) |
| `POST /api/v1/notifications/read-all` | `{"updated": N}` |
| `DELETE /api/v1/notifications/{id}` | видалити (204) |

Файли: `models/order_event.py`, `models/notification.py`, `services/order_events.py`, `services/notifications.py`,
`routers/v1/order_events.py`, `routers/v1/notifications.py`, `schemas/order_event.py`, `schemas/notification.py`,
`seed/notifications.py`; на сайті `ui/order-timeline.js`, `ui/notify-bell.js`, `pages/notifications.js`, `notifications.html`.
Демо-дані: для замовлень 1-4 історія статусів, для `client@omnitech.example` чотири сповіщення (три непрочитані).

**Розгортання на Render.** `render.yaml` у корені описує два сервіси (API з `backend/Dockerfile` і статичний сайт),
покроково: [docs/deploy.md](../deploy.md). **Тести:** 46 нових (`test_order_timeline.py`, `test_order_events_service.py`,
`test_notifications.py`, `test_notifications_service.py`). Документи: [архітектура](../architecture.md),
[посібник розробника](../developer-guide.md), [API сповіщень](../api-notifications.md),
[інструкція користувача](../user-guide/orders.md).

: щоб правки різних підрозділів не зливалися в один блок Git -->
 -->
 -->
