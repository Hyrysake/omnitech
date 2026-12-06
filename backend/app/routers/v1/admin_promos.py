"""ЗАГЛУШКА бази lab09-base. Справжній файл напише 3-andrii і замінить цей цілком.

Тут будуть: керування промокодами (/api/v1/admin/promos …).
Порожній router уже підключено в app/api/router.py: справжній файл лише має називатись так само й мати змінну router.
"""

from fastapi import APIRouter

router = APIRouter(prefix='/admin/promos', tags=['Адміністрування'])
