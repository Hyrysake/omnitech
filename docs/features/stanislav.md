# Нещодавно переглянуті, схожі товари, порівняння (2-stanislav)

Три помічники вибору товару. Інструкція користувача: [docs/user-guide/catalog.md](../user-guide/catalog.md),
опис endpoint-ів: [docs/api-recommendations.md](../api-recommendations.md).

- **Нещодавно переглянуті** (лише браузер, без API): `frontend/src/store/recent.js` зберігає до 8 товарів у `localStorage`,
  `frontend/src/ui/recent-strip.js` малює стрічку на сторінках товару й каталогу. Текст малюється через `el()`, без `innerHTML`.
- **Схожі товари:** `GET /api/v1/products/{id}/similar?limit=6`. Та сама категорія, ціна в межах ±`SIMILAR_PRICE_RANGE_PERCENT` %
  (за замовчуванням 30), найближчі за ціною першими, якщо мало, доповнюється найближчими поза діапазоном.
  Логіка: `backend/app/services/recommendations.py`, router: `backend/app/routers/v1/recommendations.py`,
  стрічка на сторінці товару: `frontend/src/ui/similar-strip.js`.
- **Порівняння:** `GET /api/v1/products/compare?ids=1,2,3` (2-4 різні номери). Відповідь містить товари, номери, яких не знайдено,
  і готові рядки таблиці з позначкою найкращого значення. Сторінка `compare.html` (`frontend/src/pages/compare.js`),
  список вибраного в `localStorage` (`frontend/src/store/compare.js`), кнопка на картках і сторінці товару (`frontend/src/ui/compare-button.js`).
  Адреса `/products/compare` підключена в роутері **перед** `/products/{product_id}`, на це є регресійний тест.
- **Довідник API** `docs/api.md` створює скрипт `scripts/make_api_docs.py` з `openapi.json` застосунку
  (`python scripts/make_api_docs.py`, перевірка актуальності: `--check`).
- **Тести:** backend `tests/integration/test_similar.py`, `test_compare.py`, `tests/unit/test_recommendations.py`, `test_compare_rows.py`;
  frontend `tests/recent-store.test.mjs`, `compare-store.test.mjs` (`npm test`).

 -->
 -->
 -->
