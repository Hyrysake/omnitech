# Посібник розробника

Для того, хто вперше відкрив репозиторій: як запустити проєкт, перевірити його та додати нову функцію так,
щоб не зламати чужу частину. Схеми й пояснення рішень: [architecture.md](architecture.md).

## 1. Що потрібно

- Python 3.11+ (у Docker образ `python:3.13-slim`), Node.js 20.19+ або 22.12+, Git.
- Docker Desktop: лише для запуску в контейнерах і перевірки `scripts/docker_smoke.py`.

## 2. Запуск

Два термінали (повний опис: [README](../README.md#як-запустити)).

```powershell
# термінал 1: API на http://127.0.0.1:8000
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -c "import secrets; open('.env', 'w').write('SECRET_KEY=' + secrets.token_urlsafe(32) + chr(10))"
python -m app.seed --reset
uvicorn app.main:app --reload

# термінал 2: сайт на http://localhost:5173
cd frontend
npm ci
npm run dev
```

Демо-акаунти: `admin@omnitech.example` / `admin123`, `client@omnitech.example` / `client123`. Другий акаунт уже має
замовлення №1 і №3 з історією статусів та сповіщеннями.

**Інший порт.** Vite має `strictPort: 5173`. Якщо порт зайнятий, запустіть `npm run dev -- --port 5910 --strictPort` і
додайте цю адресу в `CORS_ORIGINS` бекенду, наприклад `CORS_ORIGINS='["http://localhost:5910"]'`:
за замовчуванням API дозволяє лише `localhost:5173` (див. [відомі обмеження](architecture.md#6-відомі-обмеження)).

Усі змінні оточення з поясненнями: `.env.example` і [docker/config.md](docker/config.md).

## 3. Перевірки

| Що | Команда | Очікуваний результат |
|---|---|---|
| Тести бекенду | `cd backend && pytest` | усі зелені (на `lab09-base` було 330; кожна функція додає свої) |
| Покриття | `pytest --cov=app --cov-report=term-missing` | кожен новий модуль не нижче 85 % |
| Тести сайту | `cd frontend && npm test` | `node --test`, без браузера |
| Збирання | `cd frontend && npm run build` | 28 HTML-сторінок, без попереджень |
| Docker | `docker compose up --build --wait` і `python scripts/docker_smoke.py` | усі перевірки `pass` |

Тести бекенду використовують тимчасову базу (`tests/conftest.py`), робоча `backend/data/omnitech.db` не змінюється.
Стиль тесту: Arrange / Act / Assert, назва каже, що перевіряється, docstring українською.

## 4. Структура коду

```text
backend/app/
  routers/v1/    тонкі ендпоінти: схема + залежності, далі виклик сервісу
  services/      уся логіка (тут правила, транзакції, помилки)
  schemas/       що приходить і що повертається (pydantic)
  models/        таблиці (SQLAlchemy)
  core/          налаштування, помилки, безпека, події (events.py)
  seed/          демонстраційні дані (кожна частина має свій файл)
  api/           router.py (усі адреси в одному місці) і deps.py (залежності)
frontend/src/
  pages/         по одному скрипту на сторінку
  ui/            повторювані частини (картка, стани, пагінація, модулі-«гачки»)
  layout/        шапка, підвал, ефекти, вхідна функція initPage()
  store/         стан у браузері (кошик, список бажаного, промокод)
  api/client.js  єдина функція apiRequest()
```

## 5. Як додати функцію

Золоте правило: нова функція **додає** файли й лише там, де це неминуче, правиться спільний код. Тоді кілька людей
працюють паралельно, а зміни зливаються в будь-якому порядку. Так збудовано лабораторію 09.

### 5.1 Нова таблиця й ендпоінти

1. **Модель** у `models/<назва>.py` за зразком `models/order.py`: `Base`, `CreatedAtMixin`, `NO_ID_REUSE`. Імпортуйте модуль у
   `models/__init__.py`, інакше `create_all` не побачить таблицю. Існуючі таблиці не змінюйте (Alembic немає).
2. **Схеми** в `schemas/<назва>.py`: `InputModel` для вхідних даних (забороняє зайві поля), `OutputModel` для відповідей.
3. **Сервіс** у `services/<назва>.py`: функції приймають `db` першим аргументом. Помилки: `NotFoundError`, `ConflictError`,
   `UnprocessableError(message, field='...')`, `PermissionDeniedError` з `app.core.errors`; тексти українською.
4. **Роутер** у `routers/v1/<назва>.py`: змінна `router`, залежності `CurrentUser`, `AdminUser`, `DbSession`, `Id`, `Pagination`.
   Підключіть у `api/router.py` (для `/products/compare` порядок важливий: постійні адреси раніше за `/products/{id}`).
5. **Seed** (`seed/<назва>.py`): функція, що нічого не робить, якщо таблиця вже має рядки. Додайте її в `SEEDERS`.
6. **Тести** у нових файлах: unit для сервісу, integration для ендпоінтів (кожен успіх, 401, 403, 404, 422, межі).

Приклад повного ланцюжка: сповіщення (`models/notification.py`, `schemas/notification.py`, `services/notifications.py`,
`routers/v1/notifications.py`, `seed/notifications.py`, `tests/integration/test_notifications.py`).

### 5.2 Реакція на зміну замовлення (події)

Не правте `services/orders.py`. Підпишіться на подію:

```python
# services/my_feature.py
from app.core import events


def on_order_status_changed(*, db, order, new_status, **_):
    """Приймає лише іменовані аргументи; зайві (old_status) ігноруємо через **_."""
    ...                      # db.add(...)
    db.commit()              # транзакцію завершує сам обробник


def register():
    events.subscribe('order_status_changed', on_order_status_changed)   # повторний виклик безпечний
```

Потім викличте `register()` у `main.py` поруч з `order_events.register()`. Події: `order_created` (`db, order`; для гостя
`order.user_id is None`) і `order_status_changed` (`db, order, old_status, new_status`). Обробник, що кинув виняток, лише
записується в лог, його транзакція скасовується, замовлення не страждає. У тестах підписника, що падає, перевіряє
`tests/integration/test_order_events.py`.

### 5.3 Нова частина сторінки (гачок на фронтенді)

Базові сторінки мають порожні місця (`#order-timeline`, `#notify-bell`, `#similar`, `#promo-field`...) і підключають
ваш модуль через `mountLazy(() => import('../ui/my-part.js'), 'mountMyPart', slot, options)`. Якщо модуль зламається,
решта сторінки працює, а в консолі з'явиться `[omnitech] ...`. Вимоги до такого модуля:

- функція викликається багато разів (шапку перемальовує кожна зміна кошика): будьте **ідемпотентні**, таймер і слухачі
  тримайте в одному екземплярі на модуль (приклад: `ui/notify-bell.js`);
- дані лише через `apiRequest()` (токен: `auth: true`; для «тихих» фонових запитів `auth: 'optional'`, інакше 401 переведе
  на сторінку входу);
- елементи будуйте через `el()` / `render()` / `icon()` з `ui/dom.js`, **ніколи не `innerHTML`** (див. XSS у коментарі `dom.js`);
- кожен список має стани «завантажується», «порожньо», «помилка» (`ui/states.js`);
- рух: пульсацію вмикайте лише при класі `motion-on` на `<html>` і не при `prefers-reduced-motion`.

## 6. Стиль коду

- **Python.** Один модуль: одна ідея, до ~300 рядків. Коментарі й docstring **українською та про «чому»**, а не про «що».
  Рядки до ~120 символів, одинарні лапки. Роутери тонкі, логіка в сервісах.
- **JavaScript.** Звичайні ES-модулі без залежностей, коментарі українською, імена англійською. Тексти для користувача
  українською. Іконки лише з `src/styles/icons.css`, стилі переважно утилітами Tailwind і готовими класами
  (`card`, `btn`, `pill`, `alert`...). Власний CSS: новий файл `src/styles/<функція>.css`, `site.css` не правимо.
- **Доступність.** Кожна кнопка досяжна з клавіатури, значок без тексту має `aria-label`, стан не передається лише кольором.
- **Git.** Коротке повідомлення, що зроблено; перед ризикованою зміною commit. Секрети не комітяться: єдиний шаблон
  `.env.example`, реальний `.env` у `.gitignore`.

## 7. Типові проблеми

| Симптом | Причина й розв'язок |
|---|---|
| Сайт каже «Не вдалося з'єднатися із сервером» | API не запущено, або сайт відкрито на порту, якого немає в `CORS_ORIGINS` |
| `SECRET_KEY` помилка при старті | у `backend/.env` немає ключа (мінімум 32 символи) |
| Нової таблиці немає в базі | модуль моделі не імпортований у `models/__init__.py`, або стара база: `python -m app.seed --reset` |
| Дзвіночок не з'являється | ви не ввійшли: він показується лише користувачеві з токеном |
| У Vite dev шрифти й іконки не вантажаться (403) | `node_modules` лежить поза репозиторієм (junction); використайте `npm run build` і `npm run preview` |
