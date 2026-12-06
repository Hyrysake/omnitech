"""Unit-тести простих подій (app/core/events.py): підписка, виклик, ізоляція помилок."""

import pytest

from app.core import events


@pytest.fixture(autouse=True)
def clean_events():
    """Підписники живуть у пам'яті процесу, тож кожен тест починає з порожнього списку й залишає його порожнім.

    Після тесту відновлюємо те, що було до нього: застосунок міг підписати свої обробники при створенні.
    """
    saved = {name: list(handlers) for name, handlers in events._subscribers.items()}
    events.clear()
    yield
    events.clear()
    for name, handlers in saved.items():
        for handler in handlers:
            events.subscribe(name, handler)


def test_emit_calls_subscriber_with_payload():
    calls = []
    events.subscribe('order_created', lambda **payload: calls.append(payload))

    events.emit('order_created', order='x', db=None)

    assert calls == [{'order': 'x', 'db': None}]


def test_emit_without_subscribers_returns_zero():
    assert events.emit('order_created', order='x') == 0


def test_subscribe_same_handler_twice_calls_it_once():
    calls = []

    def handler(**payload):
        calls.append(1)

    events.subscribe('order_created', handler)
    events.subscribe('order_created', handler)
    events.emit('order_created')

    assert calls == [1]


def test_unsubscribe_stops_calls():
    calls = []

    def handler(**payload):
        calls.append(1)

    events.subscribe('order_created', handler)
    events.unsubscribe('order_created', handler)
    events.emit('order_created')

    assert calls == []


def test_failing_subscriber_does_not_stop_the_others():
    calls = []

    def broken(**payload):
        raise RuntimeError('помилка підписника')

    events.subscribe('order_status_changed', broken)
    events.subscribe('order_status_changed', lambda **payload: calls.append('second'))

    done = events.emit('order_status_changed')

    assert calls == ['second']
    assert done == 1


def test_failing_subscriber_rolls_back_the_session():
    class FakeSession:
        rolled_back = False

        def rollback(self):
            self.rolled_back = True

    session = FakeSession()
    events.subscribe('order_created', lambda **payload: 1 / 0)

    events.emit('order_created', db=session)

    assert session.rolled_back is True


def test_unknown_event_name_is_rejected():
    with pytest.raises(ValueError):
        events.subscribe('order_shipped_typo', lambda **payload: None)
    with pytest.raises(ValueError):
        events.emit('order_shipped_typo')
