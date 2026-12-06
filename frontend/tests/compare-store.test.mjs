// Тести сховища порівняння (src/store/compare.js) без браузера: `npm test` (вбудований node:test).
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

const memory = new Map()
globalThis.localStorage = {
  getItem: (key) => (memory.has(key) ? memory.get(key) : null),
  setItem: (key, value) => memory.set(key, String(value)),
  removeItem: (key) => memory.delete(key),
}
globalThis.window = new EventTarget()

const { COMPARE_KEY, MAX_COMPARE, clearCompare, getCompare, isInCompare, removeFromCompare, toggleCompare } =
  await import('../src/store/compare.js')

beforeEach(() => memory.clear())

test('порожній браузер: getCompare() повертає [], isInCompare() — false', () => {
  assert.deepEqual(getCompare(), [])
  assert.equal(isInCompare(1), false)
})

test('toggleCompare додає товар, а другий виклик прибирає його', () => {
  assert.deepEqual(toggleCompare(7), { ok: true, reason: null, inList: true })
  assert.equal(isInCompare(7), true)
  assert.deepEqual(toggleCompare(7), { ok: true, reason: null, inList: false })
  assert.deepEqual(getCompare(), [])
})

test('п\'ятий товар не додається: reason === "full", список не змінюється', () => {
  for (let id = 1; id <= MAX_COMPARE; id += 1) toggleCompare(id)
  assert.deepEqual(toggleCompare(99), { ok: false, reason: 'full', inList: false })
  assert.deepEqual(getCompare(), [1, 2, 3, 4])
})

test('коли список повний, товар із нього все одно можна прибрати', () => {
  for (let id = 1; id <= MAX_COMPARE; id += 1) toggleCompare(id)
  assert.equal(toggleCompare(2).inList, false)
  assert.deepEqual(getCompare(), [1, 3, 4])
})

test('номер не потрапляє у список двічі, навіть якщо сховище пошкоджене', () => {
  memory.set(COMPARE_KEY, JSON.stringify([3, 3, 5]))
  assert.deepEqual(getCompare(), [3, 5])
})

test('неправильні номери відфільтровуються зі сховища й не додаються', () => {
  memory.set(COMPARE_KEY, JSON.stringify([1, 'два', -4, 0, 2.5, null, 6]))
  assert.deepEqual(getCompare(), [1, 6])
  assert.equal(toggleCompare('5').ok, false)
  assert.equal(toggleCompare(0).ok, false)
})

test('пошкоджений JSON дає порожній список', () => {
  memory.set(COMPARE_KEY, '{не json')
  assert.deepEqual(getCompare(), [])
  memory.set(COMPARE_KEY, '"рядок"')
  assert.deepEqual(getCompare(), [])
})

test('removeFromCompare прибирає один номер, clearCompare — усі', () => {
  toggleCompare(1)
  toggleCompare(2)
  removeFromCompare(1)
  assert.deepEqual(getCompare(), [2])
  clearCompare()
  assert.deepEqual(getCompare(), [])
  assert.equal(memory.has(COMPARE_KEY), false)
})

test('кожна зміна повідомляє сторінку подією compare:changed, а відмова "full" — ні', () => {
  let events = 0
  window.addEventListener('compare:changed', () => { events += 1 })
  for (let id = 1; id <= MAX_COMPARE; id += 1) toggleCompare(id)
  assert.equal(events, MAX_COMPARE)
  toggleCompare(50)
  assert.equal(events, MAX_COMPARE)
  clearCompare()
  assert.equal(events, MAX_COMPARE + 1)
})

test('список переживає «перезавантаження» сторінки (новий імпорт модуля)', async () => {
  toggleCompare(4)
  toggleCompare(9)
  const fresh = await import('../src/store/compare.js?reload=1')
  assert.deepEqual(fresh.getCompare(), [4, 9])
})
