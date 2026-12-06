// Тести сховища промокоду (src/store/promo.js) без браузера: Node запускає їх командою `npm test` (вбудований node:test).
// sessionStorage і window у Node немає, тож підставляємо найпростіші замінники ДО імпорту модуля.
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

const memory = new Map()
globalThis.sessionStorage = {
  getItem: (key) => (memory.has(key) ? memory.get(key) : null),
  setItem: (key, value) => memory.set(key, String(value)),
  removeItem: (key) => memory.delete(key),
}
globalThis.window = new EventTarget()

const { PROMO_KEY, clearPromo, getPromo, setPromo } = await import('../src/store/promo.js')

beforeEach(() => memory.clear())

test('без збереженого коду getPromo() повертає null', () => {
  assert.equal(getPromo(), null)
})

test('setPromo зберігає код і знижку', () => {
  setPromo({ code: 'OMNI10', discount: 450 })
  assert.deepEqual(getPromo(), { code: 'OMNI10', discount: 450 })
})

test('clearPromo прибирає код', () => {
  setPromo({ code: 'OMNI10', discount: 450 })
  clearPromo()
  assert.equal(getPromo(), null)
})

test('setPromo і clearPromo повідомляють сторінку подією promo:changed', () => {
  let events = 0
  window.addEventListener('promo:changed', () => { events += 1 })
  setPromo({ code: 'OMNI10', discount: 1 })
  clearPromo()
  assert.equal(events, 2)
})

test('пошкоджений запис ігнорується', () => {
  memory.set(PROMO_KEY, '{не json')
  assert.equal(getPromo(), null)
  memory.set(PROMO_KEY, JSON.stringify({ code: 5, discount: 'багато' }))
  assert.equal(getPromo(), null)
})
