# Архітектура OmniTech

Документ описує, з чого складається система, як проходить запит, як сервіси замовлень, сповіщень і історії статусів
спілкуються через події та які таблиці є в базі. Схеми написані в Mermaid: GitHub показує їх прямо в Markdown.
Docker-частина (образи, томи, Nginx) докладніше розписана в [docker/architecture.md](docker/architecture.md).

## 1. Компоненти

```mermaid
flowchart LR
    B["Браузер"]
    subgraph front["Сайт (frontend)"]
        P["28 HTML-сторінок<br/>Vite + JavaScript"]
        L["src/api/client.js<br/>apiRequest()"]
    end
    subgraph api["API (backend, FastAPI)"]
        R["routers/<br/>тонкі ендпоінти"]
        S["services/<br/>уся логіка"]
        E["core/events.py<br/>події"]
        M["models/ + db/<br/>SQLAlchemy"]
    end
    DB[("SQLite<br/>12 таблиць")]
    MD[("media/<br/>картинки товарів")]

    B --> P --> L -->|"HTTP + JSON"| R --> S --> M --> DB
    S --> E
    S --> MD
```

Правило шарів: **роутер** лише приймає й перевіряє запит (схема, токен, номер у адресі) і викликає **сервіс**;
сервіс робить усю роботу й кидає помилки (`NotFoundError` тощо); **модель** описує таблицю. Сторінки сайту
не викликають `fetch` напряму, лише `apiRequest()`: так токен, тайм-аут і тексти помилок описані в одному місці.

### Два способи розгортання

```mermaid
flowchart TB
    subgraph docker["Docker Compose (локально, лабораторна 08)"]
        N["Nginx<br/>сайт + proxy /api"] --> A1["backend<br/>FastAPI"]
        A1 --- V[("volume<br/>omnitech-data")]
    end
    subgraph render["Render (лабораторна 09, безкоштовний план)"]
        W["omnitech-web<br/>Static Site"] -->|"HTTPS, CORS"| A2["omnitech-api<br/>Docker web service"]
        A2 --- T[("тимчасовий диск<br/>SQLite стирається")]
    end
```

У Docker сайт і API мають одну адресу (Nginx пересилає `/api`), тому CORS не потрібен. На Render це два сервіси з різними
адресами, тож API дозволяє адресу сайту через `CORS_ORIGINS`. Розгортання описано в [deploy.md](deploy.md).

## 2. Хід запиту: зміна статусу замовлення адміністратором

```mermaid
sequenceDiagram
    actor Адмін
    participant JS as Сайт (apiRequest)
    participant R as routers/v1/admin_orders.py
    participant D as api/deps.py
    participant S as services/orders.py
    participant DB as SQLite

    Адмін->>JS: вибрав статус «Відправлено»
    JS->>R: PATCH /api/v1/admin/orders/3 + Bearer-токен
    R->>D: AdminUser: перевірка токена й ролі
    D-->>R: адмін (або 401 / 403)
    R->>S: set_status(db, 3, shipped)
    S->>DB: UPDATE orders ... + COMMIT
    S-->>R: замовлення
    R-->>JS: 200 + JSON замовлення
```

Помилки мають один формат `{"detail": "...", "errors": [{"field": "...", "message": "..."}]}`: його створюють обробники
в `core/errors.py`, тому сайт показує текст сервера без додаткових перевірок.

## 3. Події: сервіс замовлень не знає про сповіщення

`services/orders.py` після `commit` лише повідомляє, що сталося: `events.emit('order_created', ...)` або
`events.emit('order_status_changed', ...)`. Хто на це реагує, сервіс не знає: модулі самі підписуються функцією
`register()`, яку `main.py` викликає один раз під час створення застосунку (шаблон «спостерігач»).

```mermaid
sequenceDiagram
    participant O as services/orders.py
    participant EV as core/events.py
    participant H as services/order_events.py
    participant N as services/notifications.py
    participant DB as SQLite

    O->>DB: UPDATE orders SET status + COMMIT
    O->>EV: emit("order_status_changed", db, order, old, new)
    EV->>H: on_order_status_changed(...)
    H->>DB: INSERT order_status_events + COMMIT
    EV->>N: on_order_status_changed(...)
    N->>DB: INSERT notifications (якщо в замовлення є користувач) + COMMIT
    Note over EV: Підписник, що впав, лише логується,<br/>його транзакція скасовується, замовлення не страждає
```

Навіщо так: (1) кожна функція лежить у власному файлі й не змушує правити чужий; (2) зламане сповіщення не повертає
клієнту 500 після того, як замовлення вже збережене; (3) нового підписника можна додати, не торкаючись сервісу замовлень.
Подія `order_status_changed` надсилається лише тоді, коли статус справді змінився: повторне «Відправлено» не створює
ні запису в історії, ні сповіщення.

### Як це бачить покупець

```mermaid
flowchart LR
    ST["Адмін змінює статус"] --> EVN["order_status_changed"]
    EVN --> T["рядок в order_status_events"]
    EVN --> NT["рядок в notifications"]
    T --> TL["стрічка на order.html<br/>GET /users/me/orders/{id}/events"]
    NT --> BELL["дзвіночок у шапці<br/>GET /notifications/unread-count"]
    NT --> PG["сторінка notifications.html"]
```

Замовлення, створені до появи стрічки (або вставлені прямо в базу), не мають записів історії. Тоді `list_events` складає
«синтетичну» стрічку (нове + поточний статус) з позначкою `synthetic: true` і **нічого не записує під час читання**.

## 4. База даних (12 таблиць)

```mermaid
erDiagram
    users ||--o{ reviews : "пише"
    users ||--o{ wishlist_items : "відкладає"
    users ||--o{ orders : "оформлює"
    users ||--o{ notifications : "отримує"
    categories ||--o{ products : "містить"
    products ||--o{ reviews : "має"
    products ||--o{ wishlist_items : ""
    products ||--o{ order_items : "куплено"
    orders ||--|{ order_items : "рядки"
    orders ||--o{ order_status_events : "історія"
    orders ||--o{ notifications : "про замовлення"
    orders ||--o| order_promos : "знижка"
    promo_codes ||--o{ order_promos : "застосовано"

    users {
        int id PK
        string name
        string email UK
        string password_hash
        string role
    }
    categories {
        int id PK
        string name UK
    }
    products {
        int id PK
        int category_id FK
        string name
        int price
        bool is_featured
    }
    reviews {
        int id PK
        int product_id FK
        int user_id FK
        int rating
        string text
    }
    wishlist_items {
        int user_id PK
        int product_id PK
    }
    orders {
        int id PK
        int user_id FK "NULL для гостя"
        int total "після знижки"
        string status
        datetime created_at
    }
    order_items {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        int price "ціна на момент покупки"
    }
    feedback {
        int id PK
        string name
        string email
        string message
        bool is_read
    }
    order_status_events {
        int id PK
        int order_id FK
        string status
        string note
        datetime created_at
    }
    notifications {
        int id PK
        int user_id FK
        string kind
        string title
        string body
        int order_id FK
        bool is_read
        datetime created_at
    }
    promo_codes {
        int id PK
        string code UK
        string discount_type
        int value
        int min_total
        int max_uses
        int used_count
        datetime expires_at
        bool is_active
        bool first_order_only
    }
    order_promos {
        int id PK
        int order_id FK
        int promo_id FK
        string code
        int discount
    }
```

Нові таблиці лабораторної 09: `order_status_events`, `notifications` (1-nazar), `promo_codes`, `order_promos` (3-andrii).
Усі вони нові, у наявні таблиці стовпці не додавалися (Alembic у проєкті немає: `create_all` створює відсутні таблиці при
запуску, а наявні не чіпає).

Що відбувається при видаленні (`ON DELETE`): історія замовлення й сповіщення користувача зникають разом із замовленням
і акаунтом (`CASCADE`); сповіщення, чиє замовлення видалили, лишається без посилання (`SET NULL`); замовлений товар
видалити не можна (`RESTRICT`), бо зламалась би історія покупок. SQLite перевіряє зовнішні ключі лише з
`PRAGMA foreign_keys = ON`, його вмикає `db/session.py`.

## 5. Рішення та їх ціна

| Рішення | Чому | Що втрачаємо |
|---|---|---|
| SQLite, один процес | нуль налаштувань, файл у томі, достатньо для навчального магазину | не масштабується на кілька серверів |
| Події в пам'яті процесу | прості, без брокера повідомлень | якщо процес упаде між commit і подією, запису історії не буде |
| Лічильник непрочитаних опитується раз на 60 с | не потрібні WebSocket чи SSE | новина доходить із затримкою до хвилини (на дії користувача лічильник оновлюється одразу) |
| Сповіщення обрізаються до `NOTIFICATIONS_KEEP` (100) на користувача | таблиця не росте нескінченно | старі сповіщення зникають |
| `created_at` з точністю до секунди | стандартна поведінка `CURRENT_TIMESTAMP` у SQLite | події в одну секунду розрізняє лише номер запису (тому в сортуванні є `id`) |

## 6. Відомі обмеження

Повний перелік з кроками відтворення: [відомі обмеження в розгортанні](deploy.md#відомі-обмеження) і README, розділ «Виправлені помилки».
Тут ті, що стосуються архітектури та швидкодії.

- **Lighthouse.** Сторінка товару 75-80 (картинки з picsum.photos, два шрифти, ефекти героя), сторінки з даними
  (каталог, кошик, замовлення, адмін-списки) 85-86. Це вимірювання на базі лабораторії 09, не виправлено свідомо.
- **CLS головної ≈ 0.09**: текст зсувається, коли веб-шрифт замінює запасний. Відомий розв'язок: запасний шрифт із `size-adjust`.
- **`site.css` має 732 рядки**: один файл для всіх компонентів. Для лабораторії 09 діє правило: нові функції додають НОВІ css-файли.
- **CORS у коді за замовчуванням** прив'язаний до `localhost:5173`; у Docker це не проблема (одна адреса), на Render
  `CORS_ORIGINS` обов'язковий.
- **Завантаження без `Content-Length`** (chunked) обмежується лише після читання; за Nginx його зупиняє проксі на 6 МБ.
- **Safari й Firefox** не перевірялись вручну (сайт використовує View Transitions, `<dialog>`, WebGL-тло): це робить QA-частина команди.
