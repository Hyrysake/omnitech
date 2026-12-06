// Порівняння товарів: до чотирьох товарів в одній таблиці.
// Номери беремо з адреси ?ids=1,2,3 (так можна надіслати порівняння другові), а якщо їх там немає — зі store/compare.js.
// Дані й рядки таблиці дає GET /api/v1/products/compare: сервер сам вирішує, яке значення «найкраще».
import { apiRequest } from '../api/client.js'
import { refreshEffects, revealIn } from '../layout/effects.js'
import { initPage } from '../layout/page.js'
import { addToCart } from '../store/cart.js'
import { MAX_COMPARE, clearCompare, getCompare, removeFromCompare } from '../store/compare.js'
import { byId, el, icon, render } from '../ui/dom.js'
import { formatPrice } from '../ui/format.js'
import { productImage } from '../ui/product-card.js'
import { renderEmpty, renderLineSkeletons, renderNotFound } from '../ui/states.js'
import { showToast } from '../ui/toast.js'

initPage({ active: 'compare' })
const box = byId('compare')

/** Номери з адреси ?ids=1,2. Порожній список, якщо параметра немає; перевіряє їх сервер (422 з поясненням). */
function idsFromUrl() {
  const raw = new URLSearchParams(location.search).get('ids')
  if (raw === null) return null
  return raw.split(',').map((part) => part.trim()).filter(Boolean).map(Number)
}

const urlIds = idsFromUrl()
let ids = urlIds ?? getCompare()
let requestNumber = 0       // номер останнього запиту: відповідь на старіший ігноруємо

/** Прибирає товар зі списку (і зі сховища, і з адреси, якщо порівняння відкрили за посиланням). */
function removeProduct(id) {
  ids = ids.filter((item) => item !== id)
  removeFromCompare(id)
  if (urlIds !== null) history.replaceState(null, '', ids.length ? `?ids=${ids.join(',')}` : location.pathname)
  load()
}

function clearAll() {
  ids = []
  clearCompare()
  if (urlIds !== null) history.replaceState(null, '', location.pathname)
  load()
}

/** Значення клітинки словами: числа й «так/ні» без службових слів API. */
function formatValue(key, value) {
  if (key === 'price') return formatPrice(value)
  if (key === 'rating') return value === null ? 'Ще немає оцінок' : `${String(value).replace('.', ',')} з 5`
  if (key === 'featured') return value ? 'Так' : 'Ні'
  return String(value)
}

/** Чи варто виділяти найкраще: якщо в усіх товарів значення однакові, «найкращого» насправді немає. */
function hasWinner(row) {
  return row.best !== null && new Set(row.values.filter((value) => value !== null)).size > 1
}

function headCell(product) {
  const href = `/product.html?id=${product.id}`
  return el('th', { scope: 'col', class: 'min-w-44 align-top' },
    el('div', { class: 'flex items-start justify-between gap-2' },
      el('a', { href, class: 'block w-28 overflow-hidden rounded-sm' }, productImage(product)),
      el('button', {
        type: 'button',
        class: 'btn-icon -mr-2 -mt-2',
        'aria-label': `Прибрати з порівняння: ${product.name}`,
        onClick: () => removeProduct(product.id),
      }, icon('x', 'text-lg'))),
    el('a', { href, class: 'mt-3 block text-base font-semibold normal-case tracking-normal hover:underline' }, product.name))
}

/** Один рядок: підпис характеристики і значення. Найкраще — золотий фон ТА слово «найкраще». */
function dataRow(row) {
  const winner = hasWinner(row) ? row.best : null
  return el('tr', {},
    el('th', { scope: 'row', class: 'sticky left-0 z-10 bg-card dark:bg-coal' }, row.label),
    row.values.map((value, index) => el('td', {
      class: index === winner ? 'bg-gold/10 font-semibold dark:bg-gold-bright/15' : '',
    },
    formatValue(row.key, value),
    index === winner && el('span', {
      class: 'ml-2 inline-flex items-center gap-1 rounded-full bg-gold px-2 py-0.5 text-xs font-semibold text-white dark:bg-gold-bright dark:text-ink',
    }, icon('check-circle', 'text-sm'), 'найкраще'))))
}

function actionsRow(products) {
  return el('tr', {},
    el('th', { scope: 'row', class: 'sticky left-0 z-10 bg-card dark:bg-coal' }, 'Покупка'),
    products.map((product) => el('td', {},
      el('button', {
        type: 'button',
        class: 'btn btn-primary',
        'aria-label': `Додати в кошик: ${product.name}`,
        onClick: () => {
          addToCart(product.id, 1)
          showToast(`«${product.name}» додано в кошик.`)
        },
      }, icon('shopping-cart-simple'), 'У кошик'))))
}

function renderTable(data) {
  const notice = data.missing.length > 0 && el('p', { class: 'alert alert-info mb-4', role: 'status' },
    icon('info', 'mr-2'), 'Деяких товарів уже немає в каталозі, тому їх прибрано з порівняння.')
  const products = data.products
  render(box,
    notice,
    el('div', { class: 'mb-4 flex flex-wrap items-center justify-between gap-3', 'data-reveal': '' },
      el('p', { class: 'muted' }, `Порівнюємо ${products.length} з ${MAX_COMPARE} товарів`),
      el('button', { type: 'button', class: 'btn btn-secondary', onClick: clearAll }, icon('trash'), 'Очистити порівняння')),
    el('div', { class: 'table-wrap', 'data-reveal': '' },
      el('table', { class: 'data-table' },
        el('caption', { class: 'sr-only' }, 'Порівняння товарів: у кожному стовпці один товар'),
        el('thead', {}, el('tr', {},
          el('th', { scope: 'col', class: 'w-28 min-w-24' }, el('span', { class: 'sr-only' }, 'Характеристика')),
          products.map(headCell))),
        el('tbody', {}, data.rows.map(dataRow), actionsRow(products)))))
  revealIn(box)
  refreshEffects()
}

function showTooFew() {
  renderEmpty(box, {
    iconName: 'scales',
    title: ids.length === 0 ? 'Порівнювати поки нічого' : 'Додайте ще один товар',
    text: 'Натисніть на значок терезів біля товару в каталозі й виберіть від 2 до 4 товарів.',
    action: el('a', { href: '/catalog.html', class: 'btn btn-primary' }, 'До каталогу'),
  })
}

async function load() {
  if (ids.length < 2) {
    requestNumber += 1
    showTooFew()
    return
  }
  const mine = ++requestNumber
  renderLineSkeletons(box, 4)
  try {
    const data = await apiRequest('/api/v1/products/compare', { query: { ids: ids.join(',') } })
    if (mine !== requestNumber) return
    // Товарів, яких уже немає, не залишаємо в збереженому списку
    for (const id of data.missing) removeFromCompare(id)
    ids = ids.filter((id) => !data.missing.includes(id))
    if (data.products.length < 2) {
      showTooFew()
      return
    }
    renderTable(data)
  } catch (error) {
    if (mine !== requestNumber) return
    renderNotFound(box, {
      title: 'Не вдалося порівняти',
      text: error.errors?.[0]?.message ?? error.message,
      action: el('div', { class: 'flex flex-wrap justify-center gap-3' },
        error.kind === 'http' ? null : el('button', { type: 'button', class: 'btn btn-secondary', onClick: load }, icon('arrow-clockwise'), 'Спробувати ще'),
        el('a', { href: '/catalog.html', class: 'btn btn-primary' }, 'До каталогу')),
    })
  }
}

load()
