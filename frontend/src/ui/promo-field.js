// Поле промокоду в підсумку кошика й оформлення замовлення. Однаково працює на обох сторінках.
// Куди вмонтовується: #promo-field (див. src/ui/promo-slot.js, його викликають cart.js і checkout.js після кожного
// малювання підсумку). Сума в «Знижка» / «До сплати» оновлюється сама: ми лише кладемо код у store/promo.js.
import { apiRequest } from '../api/client.js'
import { clearPromo, getPromo, setPromo } from '../store/promo.js'
import { el, icon, render } from './dom.js'
import { clearErrors, setBusy, showFieldError } from './forms.js'
import { formatPrice } from './format.js'

let counter = 0   // щоб id полів не повторювалися, якщо слот створюють знову після кожного перемальовування

/** «Чип» із застосованим кодом. Кнопка «Прибрати» оформлена як посилання, щоб текст коду вміщався в один рядок. */
function appliedChip(promo) {
  return el('div', { class: 'alert alert-success items-center justify-between gap-3', role: 'status' },
    el('p', { class: 'flex min-w-0 items-center gap-2' }, icon('tag', 'shrink-0 text-xl'),
      el('span', { class: 'break-words' }, `Код ${promo.code}: −${formatPrice(promo.discount)}`)),
    el('button', {
      type: 'button',
      class: 'link inline-flex min-h-11 shrink-0 items-center px-1 text-sm',
      'aria-label': `Прибрати промокод ${promo.code}`,
      onClick: () => clearPromo(),
    }, 'Прибрати'))
}

/** Форма вводу: поле + кнопка «Застосувати». Enter у полі відправляє форму. */
function codeForm(items, notice) {
  counter += 1
  const id = `promo-code-${counter}`
  const input = el('input', {
    id, name: 'code', type: 'text', maxlength: 40, autocomplete: 'off', autocapitalize: 'characters',
    spellcheck: 'false', class: 'input min-w-0 flex-1 uppercase placeholder:normal-case', placeholder: 'Наприклад, OMNI10',
    'aria-describedby': `${id}-error`,
  })
  const form = el('form', { novalidate: true, class: 'space-y-2' },
    el('label', { for: id, class: 'label' }, 'Промокод'),
    notice,
    el('div', { class: 'flex items-start gap-2' }, input, el('button', { type: 'submit', class: 'btn btn-secondary shrink-0' }, 'Застосувати')),
    el('p', { id: `${id}-error`, class: 'field-error', hidden: true }))

  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    clearErrors(form)
    const code = input.value.trim()
    if (code === '') {
      showFieldError(form, 'code', 'Введіть промокод.')
      input.focus()
      return
    }
    const done = setBusy(form.querySelector('button[type=submit]'), 'Перевіряємо…')
    try {
      // Знижку рахує сервер: він бере суму з бази й сам знає, чи код ще діє
      const result = await apiRequest('/api/v1/promos/check', { method: 'POST', auth: 'optional', body: { code, items } })
      setPromo({ code: result.code, discount: result.discount })   // подія promo:changed оновить суми й наш чип
    } catch (error) {
      done()
      showFieldError(form, 'code', error.message)
      input.focus()
    }
  })
  return form
}

/**
 * Перевіряє збережений код ще раз для актуального кошика (кількість могла змінитися).
 * Тихо: помилка мережі нічого не міняє, а недійсний код прибираємо і пояснюємо чому.
 */
async function recheck(promo, items) {
  try {
    const result = await apiRequest('/api/v1/promos/check', { method: 'POST', auth: 'optional', body: { code: promo.code, items } })
    if (result.discount !== promo.discount) setPromo({ code: result.code, discount: result.discount })
    return null
  } catch (error) {
    if (error.status !== 422) return null
    clearPromo()
    return `Промокод ${promo.code} більше не діє: ${error.message}`
  }
}

export async function mountPromoField(slot, { items }) {
  let notice = null    // пояснення, чому код зник; живе до наступного малювання підсумку

  function draw() {
    const promo = getPromo()
    render(slot, promo ? appliedChip(promo) : codeForm(items, notice))
  }

  // Слот знищується разом із підсумком: слухач живе, доки слот на сторінці, і сам прибирається
  function onChange() {
    if (!slot.isConnected) {
      window.removeEventListener('promo:changed', onChange)
      return
    }
    notice = null
    draw()
  }
  window.addEventListener('promo:changed', onChange)

  draw()
  const promo = getPromo()
  if (!promo) return
  const message = await recheck(promo, items)
  if (message && slot.isConnected) {
    notice = el('p', { class: 'alert alert-info', role: 'status' }, icon('info', 'mt-0.5 shrink-0 text-xl'), el('span', {}, message))
    draw()
  }
}
