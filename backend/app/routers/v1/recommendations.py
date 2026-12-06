"""ЗАГЛУШКА бази lab09-base. Справжній файл напише 2-stanislav і замінить цей цілком.

Тут будуть: схожі товари й порівняння (/products/{id}/similar, /products/compare).
Порожній router уже підключено в app/api/router.py: справжній файл лише має називатись так само й мати змінну router.
"""

from fastapi import APIRouter

router = APIRouter(prefix='/products', tags=['Товари'])
