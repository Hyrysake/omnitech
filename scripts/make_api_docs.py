"""Створює docs/api.md з openapi.json застосунку (довідник усіх endpoint-ів).

Чому скрипт, а не ручний текст: довідник, написаний руками, швидко застаріває. Тут він завжди
збігається з кодом, бо береться з тієї самої схеми, яку FastAPI показує на сторінці /docs.

    python scripts/make_api_docs.py            перезаписати docs/api.md
    python scripts/make_api_docs.py --check    лише перевірити, що файл актуальний (код виходу 1, якщо ні)
    python scripts/make_api_docs.py --openapi file.json   взяти схему з готового файлу замість застосунку

Запускати з кореня репозиторію в середовищі, де встановлено backend/requirements.txt.
Базу даних скрипт не чіпає: схема будується без запитів, а для імпорту застосунку підставляється тимчасова.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'docs' / 'api.md'
METHODS = ('get', 'post', 'put', 'patch', 'delete')

INTRO = """\
# Довідник API

> Файл створено скриптом `scripts/make_api_docs.py` з `openapi.json` застосунку. Вручну його не редагують:
> змініть код або опис endpoint-а й запустіть скрипт знову (`python scripts/make_api_docs.py`).
> Живий інтерактивний варіант: `/docs` (Swagger UI) на запущеному сервері.

## Загальні правила

- **Адреси.** Усі endpoint-и починаються з `/api/v1/` (основна версія) або `/api/v2/` (товари з категорією й рейтингом усередині).
  Перевірка стану сервера: `GET /api/health`.
- **Вхід.** Токен отримують через `POST /api/v1/auth/token` і надсилають у заголовку `Authorization: Bearer <токен>`.
  Без токена на захищений endpoint сервер відповідає 401, звичайному покупцеві на endpoint адміністратора — 403.
- **Формат помилки.** Завжди JSON `{"detail": "Текст українською", "errors": [{"field": "ids", "message": "..."}]}`;
  поле `errors` є лише для 422 (неправильні дані) і 400, пов'язаних з конкретним полем.
- **Сторінки.** Списки повертають `{"items": [...], "total": N, "page": 1, "size": 12, "pages": M}`;
  параметри `page` (від 1) і `size`.
- **Номери в адресі** (`/products/{product_id}`) — цілі числа від 1 до 2147483647; інакше 422.
- **Коди відповідей:** 200 успіх, 201 створено, 204 успіх без тіла, 400 і 422 помилка в запиті, 401 потрібен вхід,
  403 недостатньо прав, 404 не знайдено, 409 суперечить наявним даним.

Описи endpoint-ів лабораторної 09 з прикладами запитів і відповідей: [api-recommendations.md](api-recommendations.md)
(схожі товари й порівняння), [api-promos.md](api-promos.md) (промокоди, повторне замовлення),
[api-notifications.md](api-notifications.md) (сповіщення, історія статусів).

"""

SUCCESS_TEXT = {'200': 'Успішно', '201': 'Створено', '204': 'Успішно, без тіла відповіді'}


def load_schema(path: str | None) -> dict:
    """Схема з файлу або з самого застосунку."""
    if path:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    # Застосунок читає налаштування при імпорті, тож даємо йому тимчасові значення (робочу базу не чіпаємо)
    tmp = tempfile.mkdtemp(prefix='omnitech-docs-')
    os.environ.setdefault('SECRET_KEY', 'docs-only-secret-key-not-for-production-0123456789')
    os.environ.setdefault('DATABASE_URL', f'sqlite:///{Path(tmp, "docs.db").as_posix()}')
    os.environ.setdefault('MEDIA_DIR', str(Path(tmp, 'media')))
    sys.path.insert(0, str(ROOT / 'backend'))
    from app.main import app
    return app.openapi()


def ref_name(ref: str) -> str:
    return ref.rsplit('/', 1)[-1]


def type_name(schema: dict) -> str:
    """Короткий опис типу: integer, string, list[Product], integer | null..."""
    if '$ref' in schema:
        return ref_name(schema['$ref'])
    if 'anyOf' in schema:
        return ' | '.join(type_name(part) for part in schema['anyOf'])
    if 'enum' in schema:
        return ' / '.join(str(value) for value in schema['enum'])
    kind = schema.get('type', 'object')
    if kind == 'array':
        return f"list[{type_name(schema.get('items', {}))}]"
    return kind


def limits(schema: dict) -> str:
    """Обмеження значення: мінімум, максимум, довжина, значення за замовчуванням."""
    parts = []
    for key, label in (('minimum', 'від'), ('maximum', 'до'), ('exclusiveMinimum', 'більше за'),
                       ('minLength', 'мін. довжина'), ('maxLength', 'макс. довжина')):
        if key in schema:
            parts.append(f'{label} {schema[key]}')
    if 'default' in schema:
        parts.append(f"за замовчуванням `{json.dumps(schema['default'], ensure_ascii=False)}`")
    return ', '.join(parts)


def cell(text: str) -> str:
    """Текст для клітинки таблиці: без переносів рядків і без символу |, який ламає таблицю."""
    return str(text).replace('\n', ' ').replace('|', '/').strip()


def access(path: str, operation: dict) -> str:
    if 'security' not in operation:
        return 'відкритий'
    return 'лише адміністратор' if '/admin/' in path else 'потрібен вхід'


def parameter_rows(operation: dict) -> list[str]:
    rows = []
    for param in operation.get('parameters', []):
        schema = param.get('schema', {})
        note = ' '.join(filter(None, [param.get('description', ''), limits(schema)]))
        required = 'так' if param.get('required') else 'ні'
        rows.append(f"| `{param['name']}` | {param['in']} | {cell(type_name(schema))} | {required} | {cell(note)} |")
    return rows


def body_schema(operation: dict, components: dict) -> tuple[str, list[str]] | None:
    """Назва схеми тіла запиту й рядки таблиці його полів (JSON, форма або файл)."""
    content = operation.get('requestBody', {}).get('content', {})
    for media_type, media in content.items():
        schema = media.get('schema', {})
        name = ref_name(schema['$ref']) if '$ref' in schema else ''
        spec = components.get(name, schema)
        required = spec.get('required', [])
        rows = []
        for field, field_schema in spec.get('properties', {}).items():
            note = ' '.join(filter(None, [field_schema.get('description', ''), limits(field_schema)]))
            rows.append(f"| `{field}` | {cell(type_name(field_schema))} | {'так' if field in required else 'ні'} | {cell(note)} |")
        return f'{media_type}' + (f', схема `{name}`' if name else ''), rows
    return None


def response_lines(operation: dict) -> list[str]:
    lines = []
    for code, response in operation.get('responses', {}).items():
        text = SUCCESS_TEXT.get(code) if code in SUCCESS_TEXT else response.get('description', '')
        schema = response.get('content', {}).get('application/json', {}).get('schema')
        shape = f' (тіло: `{type_name(schema)}`)' if schema else ''
        lines.append(f'- `{code}`: {cell(text)}{shape}')
    return lines


def operation_section(method: str, path: str, operation: dict, components: dict) -> list[str]:
    lines = [f'#### `{method.upper()} {path}`', '', f"**{operation.get('summary', '')}**. Доступ: {access(path, operation)}.", '']
    if operation.get('description'):
        lines += [operation['description'].strip(), '']
    rows = parameter_rows(operation)
    if rows:
        lines += ['| Параметр | Де | Тип | Обов\'язковий | Опис |', '|---|---|---|---|---|', *rows, '']
    body = body_schema(operation, components)
    if body:
        lines += [f'Тіло запиту: {body[0]}.', '']
        if body[1]:
            lines += ['| Поле | Тип | Обов\'язкове | Опис |', '|---|---|---|---|', *body[1], '']
    lines += ['Відповіді:', '', *response_lines(operation), '']
    return lines


def build_markdown(schema: dict) -> str:
    components = schema.get('components', {}).get('schemas', {})
    by_tag: dict[str, list[tuple[str, str, dict]]] = {}
    for path, item in schema['paths'].items():
        for method in METHODS:
            if method in item:
                by_tag.setdefault(item[method].get('tags', ['Інше'])[0], []).append((method, path, item[method]))
    descriptions = {tag['name']: tag.get('description', '') for tag in schema.get('tags', [])}
    order = [tag['name'] for tag in schema.get('tags', []) if tag['name'] in by_tag]
    order += [tag for tag in by_tag if tag not in order]

    lines = [INTRO]
    total = sum(len(items) for items in by_tag.values())
    lines += [f'Усього endpoint-ів: **{total}** у {len(order)} розділах.', '']
    for tag in order:
        lines += [f'## {tag}', '']
        if descriptions.get(tag):
            lines += [descriptions[tag], '']
        for method, path, operation in by_tag[tag]:
            lines += operation_section(method, path, operation, components)
    return '\n'.join(lines).rstrip() + '\n'


def main() -> int:
    parser = argparse.ArgumentParser(description='Створює docs/api.md з openapi.json')
    parser.add_argument('--openapi', help='шлях до готового openapi.json (інакше схема береться із застосунку)')
    parser.add_argument('--check', action='store_true', help='не писати файл, лише перевірити, що він актуальний')
    args = parser.parse_args()

    text = build_markdown(load_schema(args.openapi))
    if args.check:
        current = OUTPUT.read_text(encoding='utf-8') if OUTPUT.exists() else ''
        if current != text:
            print('docs/api.md застарів: запустіть python scripts/make_api_docs.py')
            return 1
        print('docs/api.md актуальний')
        return 0
    OUTPUT.write_text(text, encoding='utf-8', newline='\n')
    print(f'Записано {OUTPUT.relative_to(ROOT)}: {len(text.splitlines())} рядків')
    return 0


if __name__ == '__main__':
    sys.exit(main())
