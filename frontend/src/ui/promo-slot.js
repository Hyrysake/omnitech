// Місце для промокоду в підсумку кошика й оформлення замовлення + рядок «Знижка» і сума «До сплати».
// Саме поле вводу малює src/ui/promo-field.js (його пише 3-andrii). Тут лише спільна частина: де воно стоїть
// і як після застосування коду змінюються суми. Так cart.js і checkout.js не дублюють цей код.
import { getPromo } from '../store/promo.js'
import { el } from './dom.js'
import { formatPrice } from './format.js'
import { mountLazy } from './lazy.js'

let subtotal = 0   // сума без знижки для підсумку, що зараз на екрані

/** Два елементи для підсумку: місце під поле коду (#promo-field) і прихований рядок знижки (#sum-discount). */
export function promoRows() {
  return [
    el('div', { id: 'promo-field' }),
    el('p', { id: 'sum-discount', class: 'sum-line', hidden: true }, el('span', {}, 'Знижка'), el('span', { class: 'tabular-nums' })),
  ]
}

/** Оновлює рядок знижки й «До сплати» (#sum-total). Знижка не може перевищити суму. */
function updateTotals() {
  const row = document.getElementById('sum-discount')
  const total = document.getElementById('sum-total')
  if (!row || !total) return
  const promo = getPromo()
  const discount = promo ? Math.min(promo.discount, subtotal) : 0
  row.hidden = discount === 0
  row.lastElementChild.textContent = `−${formatPrice(discount)}`
  total.textContent = formatPrice(subtotal - discount)
}

window.addEventListener('promo:changed', updateTotals)

/** Викликається після кожного малювання підсумку: показує знижку і підключає поле коду. */
export function startPromo({ items, subtotal: sum }) {
  subtotal = sum
  updateTotals()
  mountLazy(() => import('./promo-field.js'), 'mountPromoField', document.getElementById('promo-field'), { items, subtotal: sum })
}
