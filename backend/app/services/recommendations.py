"""Схожі товари й порівняння товарів.

Обидві функції лише читають каталог, тому нових таблиць не потрібно.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import MAX_ID
from app.core.config import settings
from app.core.errors import UnprocessableError
from app.models import Product
from app.schemas.catalog import ProductOutV2
from app.services import catalog as catalog_service

MIN_COMPARE = 2
MAX_COMPARE = 4


# ---------- Спільне ----------


def _with_ratings(db: Session, products: list[Product]) -> list[ProductOutV2]:
    """Товари у форматі API v2. Рейтинги для всіх одним запитом, а не окремим запитом на кожен товар."""
    ratings = catalog_service.rating_summary(db, [product.id for product in products])
    return [ProductOutV2.model_validate({**ProductOutV2.base_fields(product), 'rating': ratings[product.id]})
            for product in products]


# ---------- Схожі товари ----------


def price_bounds(price: int, percent: int) -> tuple[int, int]:
    """Межі «схожої» ціни: price ± percent %, обидві межі входять у діапазон.

    Лише цілі числа: на дробах 0.7 * 999 легко отримати 699.3 і помилитись на копійку.
    Нижню межу округляємо вгору, верхню вниз, щоб у діапазон потрапляли тільки цілі гривні,
    які справді не виходять за відсоток.
    """
    low = -((-price * (100 - percent)) // 100)     # стеля від ділення
    high = price * (100 + percent) // 100          # підлога від ділення
    return low, high


def similar_products(db: Session, product_id: int, limit: int) -> list[ProductOutV2]:
    """Товари тієї ж категорії зі схожою ціною.

    1) спершу ті, що в діапазоні ціни, найближчі за ціною першими (за рівної різниці — менший id);
    2) якщо їх менше за limit, добираємо найближчих за ціною з тієї ж категорії поза діапазоном.
    Товари інших категорій не показуємо ніколи: порівнювати ноутбук зі смартфоном немає сенсу.
    """
    product = catalog_service.get_product(db, product_id)
    low, high = price_bounds(product.price, settings.similar_price_range_percent)
    distance = func.abs(Product.price - product.price)
    base = select(Product).where(Product.category_id == product.category_id, Product.id != product.id)

    found = list(db.scalars(
        base.where(Product.price.between(low, high)).order_by(distance, Product.id).limit(limit)))
    if len(found) < limit:
        taken = [item.id for item in found]
        rest = db.scalars(
            base.where(Product.id.not_in(taken)).order_by(distance, Product.id).limit(limit - len(found)))
        found += list(rest)
    return _with_ratings(db, found)


# ---------- Порівняння ----------


def parse_ids(raw: str) -> list[int]:
    """«1, 2,3» -> [1, 2, 3]. Усі помилки належать полю ids (422).

    Спершу рахуємо елементи, потім перевіряємо кожен: так «a» дає «Потрібно 2-4 товари»,
    а «1,a» — «мають бути цілими числами».
    """
    parts = [part.strip() for part in raw.split(',')]
    if not MIN_COMPARE <= len(parts) <= MAX_COMPARE:
        raise UnprocessableError('Потрібно 2-4 товари.', field='ids')
    ids = []
    for part in parts:
        # isascii: isdigit() пропускає й цифри інших абеток, а int() їх би прийняв
        if not (part.isascii() and part.isdigit()) or not 0 < int(part) <= MAX_ID:
            raise UnprocessableError('Номери мають бути цілими додатними числами.', field='ids')
        ids.append(int(part))
    if len(set(ids)) != len(ids):
        raise UnprocessableError('Номери мають бути різними.', field='ids')
    return ids


def _best_index(values: list, pick_max: bool) -> int | None:
    """Індекс найкращого значення (порожні значення None пропускаємо). При рівності виграє перший."""
    filled = [(index, value) for index, value in enumerate(values) if value is not None]
    if not filled:
        return None
    best_value = (max if pick_max else min)(value for _, value in filled)
    return next(index for index, value in filled if value == best_value)


def build_rows(products: list[ProductOutV2]) -> list[dict]:
    """Рядки таблиці порівняння. Для одного товару (і для нуля) «найкращого» не буває: best = None."""
    several = len(products) > 1
    prices = [item.price for item in products]
    averages = [item.rating.average for item in products]
    counts = [item.rating.count for item in products]
    # Якщо відгуків немає в жодного товару, «найбільше відгуків» нічого не означає
    reviews_best = _best_index(counts, pick_max=True) if max(counts, default=0) > 0 else None
    return [
        {'key': 'price', 'label': 'Ціна, грн', 'values': prices,
         'best': _best_index(prices, pick_max=False) if several else None},
        {'key': 'rating', 'label': 'Середня оцінка', 'values': averages,
         'best': _best_index(averages, pick_max=True) if several else None},
        {'key': 'reviews', 'label': 'Кількість відгуків', 'values': counts,
         'best': reviews_best if several else None},
        {'key': 'category', 'label': 'Категорія', 'values': [item.category.name for item in products],
         'best': None},
        {'key': 'featured', 'label': 'Популярний', 'values': [item.is_featured for item in products],
         'best': None},
    ]


def compare_products(db: Session, ids: list[int]) -> dict:
    """Знаходить товари за номерами (у порядку ids). Номери, яких немає, не є помилкою: йдуть у missing."""
    found = {product.id: product for product in db.scalars(select(Product).where(Product.id.in_(ids)))}
    products = _with_ratings(db, [found[item] for item in ids if item in found])
    missing = [item for item in ids if item not in found]
    return {'products': products, 'missing': missing, 'rows': build_rows(products)}
