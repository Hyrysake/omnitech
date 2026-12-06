"""Схожі товари й порівняння (API v1).

Цей router підключено ПЕРЕД products.router (див. app/api/router.py): інакше адреса
/products/compare потрапила б у /products/{product_id}, і слово «compare» не пройшло б як число.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, Id
from app.schemas.catalog import ProductOutV2
from app.schemas.common import error_responses
from app.schemas.recommendation import CompareOut
from app.services import recommendations as recommendations_service

router = APIRouter(prefix='/products', tags=['Товари'])


@router.get('/compare', response_model=CompareOut, summary='Порівняння 2-4 товарів',
            responses=error_responses(422))
def compare(db: DbSession,
            ids: Annotated[str, Query(description='Від 2 до 4 різних номерів через кому, наприклад 1,2,3',
                                      examples=['1,2,3'])]):
    """Товари в порядку ids, рядки таблиці з позначкою найкращого значення й номери, яких не знайдено."""
    return recommendations_service.compare_products(db, recommendations_service.parse_ids(ids))


@router.get('/{product_id}/similar', response_model=list[ProductOutV2], summary='Схожі товари',
            responses=error_responses(404, 422))
def similar(product_id: Id, db: DbSession,
            limit: Annotated[int, Query(ge=1, le=12, description='Скільки товарів повернути')] = 6):
    """Та ж категорія, ціна в межах ±30 % (налаштування), найближчі за ціною першими."""
    return recommendations_service.similar_products(db, product_id, limit)
