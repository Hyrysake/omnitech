"""ЗАГЛУШКА бази lab09-base. Справжній файл напише 1-nazar і замінить цей цілком.

Тут будуть: стрічка статусів (GET /api/v1/users/me/orders/{id}/events …).
Порожній router уже підключено в app/api/router.py: справжній файл лише має називатись так само й мати змінну router.
"""

from fastapi import APIRouter

router = APIRouter(tags=['Замовлення'])
