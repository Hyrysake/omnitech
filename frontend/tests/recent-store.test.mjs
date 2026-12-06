// Тести сховища «нещодавно переглянуті» (src/store/recent.js) без браузера: `npm test` (вбудований node:test).
// localStorage і window у Node немає, тож підставляємо найпростіші замінники ДО імпорту модуля.
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

const memory = new Map()
globalThis.localStorage = {
  getItem: (key) => (memory.has(key) ? memory.get(key) : null),
  setItem: (key, value) => memory.set(key, String(value)),
  removeItem: (key) => memory.delete(key),
}
globalThis.window = new EventTarget()

const { MAX_RECENT, RECENT_KEY, clearRecent, getRecent, removeRecent, trackView } = await import('../src/store/recent.js')

beforeEach(() => memory.clear())

/** Товар у форматі API v2 (скільки полів потрібно сховищу). */
function product(id, extra = {}) {
  return { id, name: `Товар ${id}`, price: 1000 + id, image_url: `/img/${id}.jpg`, category: { id: 1, name: 'Ноутбуки' }, ...extra }
}

test('порожній браузер: getRecent() повертає []', () => {
  assert.deepEqual(getRecent(), [])
})

test('trackView додає товар з потрібними полями', () => {
  trackView(product(5))
  assert.deepEqual(getRecent(), [
    { id: 5, name: 'Товар 5', price: 1005, image_url: '/img/5.jpg', category_name: 'Ноутбуки' },
  ])
})

test('найновіший перегляд стоїть першим', () => {
  trackView(product(1))
  trackView(product(2))
  trackView(product(3))
  assert.deepEqual(getRecent().map((item) => item.id), [3, 2, 1])
})

test('повторний перегляд переносить товар на початок без дубліката', () => {
  trackView(product(1))
  trackView(product(2))
  trackView(product(1))
  assert.deepEqual(getRecent().map((item) => item.id), [1, 2])
})

test('повторний перегляд оновлює ціну й назву', () => {
  trackView(product(1))
  trackView(product(1, { name: 'Нова назва', price: 777 }))
  const [item] = getRecent()
  assert.equal(item.name, 'Нова назва')
  assert.equal(item.price, 777)
})

test('зберігається не більше MAX_RECENT товарів, найстаріші випадають', () => {
  for (let id = 1; id <= MAX_RECENT + 3; id += 1) trackView(product(id))
  const ids = getRecent().map((item) => item.id)
  assert.equal(ids.length, MAX_RECENT)
  assert.equal(ids[0], MAX_RECENT + 3)
  assert.ok(!ids.includes(1))
})

test('товар без правильного id або назви ігнорується', () => {
  for (const bad of [null, undefined, {}, product(0), product(-3), product(1.5), product('7'), product(2, { name: '' }), product(2, { name: 42 })]) {
    trackView(bad)
  }
  assert.deepEqual(getRecent(), [])
})

test('пошкоджений JSON у сховищі дає порожній список, а новий перегляд його виправляє', () => {
  memory.set(RECENT_KEY, '{не json')
  assert.deepEqual(getRecent(), [])
  trackView(product(4))
  assert.deepEqual(getRecent().map((item) => item.id), [4])
})

test('записи неправильної форми відфільтровуються', () => {
  memory.set(RECENT_KEY, JSON.stringify([
    { id: 1, name: 'Добрий', price: 10 },
    { id: 'два', name: 'Поганий id', price: 10 },
    { id: 3, name: 'Без ціни' },
    null,
    'рядок',
  ]))
  assert.deepEqual(getRecent().map((item) => item.id), [1])
})

test('текст з розміткою зберігається як є: екранує його стрічка, яка не користується innerHTML', () => {
  trackView(product(9, { name: '<img src=x onerror=alert(1)>' }))
  assert.equal(getRecent()[0].name, '<img src=x onerror=alert(1)>')
})

test('removeRecent прибирає один товар, clearRecent — усі', () => {
  trackView(product(1))
  trackView(product(2))
  removeRecent(1)
  assert.deepEqual(getRecent().map((item) => item.id), [2])
  clearRecent()
  assert.deepEqual(getRecent(), [])
  assert.equal(memory.has(RECENT_KEY), false)
})

test('кожна зміна повідомляє сторінку подією recent:changed', () => {
  let events = 0
  window.addEventListener('recent:changed', () => { events += 1 })
  trackView(product(1))
  removeRecent(1)
  clearRecent()
  assert.equal(events, 3)
})

test('список переживає «перезавантаження» сторінки (новий імпорт модуля)', async () => {
  trackView(product(8))
  const fresh = await import('../src/store/recent.js?reload=1')
  assert.deepEqual(fresh.getRecent().map((item) => item.id), [8])
})
