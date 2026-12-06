"""ЗАГЛУШКА бази lab09-base. Справжній файл напише 1-nazar і замінить цей цілком.

Тут будуть: сповіщення (GET /api/v1/notifications …).
Порожній router уже підключено в app/api/router.py: справжній файл лише має називатись так само й мати змінну router.
"""

from fastapi import APIRouter

router = APIRouter(prefix='/notifications', tags=['Сповіщення'])
