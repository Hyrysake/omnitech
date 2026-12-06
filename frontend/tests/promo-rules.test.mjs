// Тести правил адмінки промокодів (src/pages/admin/promo-rules.js) без браузера: `npm test`.
// Правила форми приймають (значення, форма), тож замість справжньої форми підставляємо об'єкт з потрібним полем.
import assert from 'node:assert/strict'
import { test } from 'node:test'

const { PROMO_RULES, describeDiscount, describeUses, optionalNumber, promoStatus } = await import('../src/pages/admin/promo-rules.js')

/** Перша помилка поля або null: так само працює validateForm. */
function firstError(field, value, type = 'percent') {
  const form = { elements: { discount_type: { value: type } } }
  return PROMO_RULES[field].map((rule) => rule(value, form)).find(Boolean) ?? null
}

const NOW = Date.parse('2026-11-18T12:00:00Z')
const promo = (changes = {}) => ({ is_active: true, expires_at: null, max_uses: null, used_count: 0, ...changes })

test('код: порожній, закороткий, з пробілом чи кирилицею не проходить', () => {
  assert.equal(firstError('code', ''), 'Вкажіть код.')
  for (const bad of ['ab', 'SPRING 20', 'Знижка', 'A'.repeat(41)]) {
    assert.match(firstError('code', bad), /^Код: 3–40/)
  }
})

test('код: межі довжини та дозволені символи', () => {
  for (const good of ['abc', 'OMNI10', 'spring_20-a', 'A'.repeat(40)]) assert.equal(firstError('code', good), null)
})

test('відсоток: 1 і 90 можна, 0 і 91 ні', () => {
  assert.equal(firstError('value', '1'), null)
  assert.equal(firstError('value', '90'), null)
  assert.match(firstError('value', '0'), /не менше за 1/)
  assert.match(firstError('value', '91'), /від 1 до 90/)
})

test('гривні: до 100 000 включно, а 90 і більше для фіксованої знижки не заважає', () => {
  assert.equal(firstError('value', '91', 'fixed'), null)
  assert.equal(firstError('value', '100000', 'fixed'), null)
  assert.match(firstError('value', '100001', 'fixed'), /не більше за 100000/)
})

test('значення має бути цілим числом', () => {
  assert.equal(firstError('value', ''), 'Вкажіть розмір знижки.')
  assert.equal(firstError('value', '10,5'), 'Має бути цілим числом.')
  assert.equal(firstError('value', '-5'), 'Має бути цілим числом.')
})

test('мінімальна сума й ліміт: порожнє поле дозволене, нуль у ліміті ні', () => {
  assert.equal(firstError('min_total', ''), null)
  assert.equal(firstError('min_total', '0'), null)
  assert.equal(firstError('max_uses', ''), null)
  assert.match(firstError('max_uses', '0'), /не менше за 1/)
})

test('optionalNumber: порожній рядок це null, інакше число', () => {
  assert.equal(optionalNumber(''), null)
  assert.equal(optionalNumber('15'), 15)
  assert.equal(optionalNumber('0'), 0)
})

test('describeDiscount і describeUses', () => {
  assert.equal(describeDiscount({ discount_type: 'percent', value: 10 }), '10 %')
  assert.equal(describeDiscount({ discount_type: 'fixed', value: 200 }), '200 грн')
  assert.equal(describeUses({ used_count: 3, max_uses: 10 }), '3 / 10')
  assert.equal(describeUses({ used_count: 3, max_uses: null }), '3 / без ліміту')
})

test('promoStatus: діє, вимкнено, термін минув, вичерпано', () => {
  assert.equal(promoStatus(promo(), NOW).label, 'Діє')
  assert.equal(promoStatus(promo({ is_active: false }), NOW).label, 'Вимкнено')
  assert.equal(promoStatus(promo({ expires_at: '2026-11-18T11:59:59' }), NOW).label, 'Термін минув')
  assert.equal(promoStatus(promo({ expires_at: '2026-11-18T12:00:01' }), NOW).label, 'Діє')
  assert.equal(promoStatus(promo({ max_uses: 2, used_count: 2 }), NOW).label, 'Вичерпано')
})

test('promoStatus: вимкнений код лишається «Вимкнено», навіть якщо він і прострочений', () => {
  assert.equal(promoStatus(promo({ is_active: false, expires_at: '2020-01-01T00:00:00' }), NOW).label, 'Вимкнено')
})
