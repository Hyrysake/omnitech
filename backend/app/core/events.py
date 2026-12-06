"""Прості події (шаблон «спостерігач»): один код каже «щось сталося», інший підписаний і реагує.

Навіщо: сервіс замовлень не повинен знати про сповіщення чи історію статусів. Він лише викликає
emit('order_status_changed', ...), а модулі, які цікавляться цією подією, самі підписалися через subscribe().
Тому кожен учасник команди додає свою реакцію у своєму файлі й не чіпає чужі.

Відомі події (імена фіксовані, нову подію спершу додають у EVENTS):
  order_created         db, order                              — замовлення щойно оформлено (після commit)
  order_status_changed  db, order, old_status, new_status      — адмін змінив статус (після commit)
Підписник отримує лише іменовані аргументи: def on_x(*, db, order, **_): ...
"""

import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)

EVENTS = ('order_created', 'order_status_changed')

_subscribers: dict[str, list[Callable]] = {name: [] for name in EVENTS}


def _check(name: str) -> None:
    """Опечатка в імені події не повинна мовчки означати «подія без підписників»."""
    if name not in _subscribers:
        raise ValueError(f'Невідома подія {name!r}. Відомі: {", ".join(EVENTS)}')


def subscribe(name: str, handler: Callable) -> None:
    """Підписує функцію на подію. Повторна підписка тієї самої функції ігнорується (безпечно викликати двічі)."""
    _check(name)
    if handler not in _subscribers[name]:
        _subscribers[name].append(handler)


def unsubscribe(name: str, handler: Callable) -> None:
    """Скасовує підписку (для тестів). Якщо підписки не було, нічого не робить."""
    _check(name)
    if handler in _subscribers[name]:
        _subscribers[name].remove(handler)


def clear(name: str | None = None) -> None:
    """Прибирає всіх підписників однієї події або всіх подій (для тестів)."""
    for key in ([name] if name else list(_subscribers)):
        _check(key)
        _subscribers[key].clear()


def emit(name: str, **payload) -> int:
    """Викликає всіх підписників. Повертає, скільки з них відпрацювало без помилки.

    Помилка в підписнику лише записується в лог: замовлення вже збережене, і клієнт не має отримати 500
    через те, що, наприклад, не вдалося створити сповіщення. Якщо підписник зламав транзакцію, її скасовують.
    """
    _check(name)
    done = 0
    for handler in list(_subscribers[name]):      # копія списку: підписник може відписатися під час виклику
        try:
            handler(**payload)
            done += 1
        except Exception:                          # noqa: BLE001 — навмисно ловимо все, див. docstring
            logger.exception('Підписник %s події %s завершився помилкою', getattr(handler, '__name__', handler), name)
            if payload.get('db') is not None:
                payload['db'].rollback()
    return done
