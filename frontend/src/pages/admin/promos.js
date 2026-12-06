// Адмін-панель, «Промокоди»: GET/POST /api/v1/admin/promos, вимкнення (PATCH), видалення (DELETE)
import { apiRequest, isAbort } from '../../api/client.js'
import { initAdminPage } from '../../layout/admin.js'
import { confirmDialog } from '../../ui/dialog.js'
import { byId, el, icon } from '../../ui/dom.js'
import { fieldValue, setBusy, showFieldError, showServerErrors, validateForm } from '../../ui/forms.js'
import { formatDateTime } from '../../ui/format.js'
import { pageFromUrl, rememberPage, renderPagination } from '../../ui/pagination.js'
import { doneLoading, renderEmpty, renderError, renderLineSkeletons } from '../../ui/states.js'
import { dataTable } from '../../ui/table.js'
import { showToast } from '../../ui/toast.js'
import { describeDiscount, describeUses, optionalNumber, PROMO_RULES, promoStatus } from './promo-rules.js'

const list = byId('list')
const pagination = byId('pagination')
const totalLabel = byId('total')
const addForm = byId('add-form')
let currentPage = pageFromUrl()
let controller = null

const COLUMNS = [
  {
    label: 'Код',
    cell: (promo) => el('div', {},
      el('p', { class: 'font-mono font-semibold' }, promo.code),
      promo.description && el('p', { class: 'muted text-sm' }, promo.description),
      promo.first_order_only && el('p', { class: 'muted text-sm' }, 'Лише перше замовлення')),
  },
  { label: 'Знижка', cell: describeDiscount, class: 'whitespace-nowrap tabular-nums' },
  { label: 'Від суми', cell: (promo) => (promo.min_total > 0 ? `${promo.min_total} грн` : '—'), class: 'whitespace-nowrap tabular-nums' },
  { label: 'Використано', cell: describeUses, class: 'whitespace-nowrap tabular-nums' },
  { label: 'Діє до', cell: (promo) => (promo.expires_at ? formatDateTime(promo.expires_at) : 'без терміну'), class: 'whitespace-nowrap' },
  {
    label: 'Стан',
    cell: (promo) => {
      const status = promoStatus(promo)
      return el('span', { class: `inline-block whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${status.class}` }, status.label)
    },
  },
  {
    label: 'Дії',
    headClass: 'text-right',
    class: 'text-right',
    cell: (promo) => el('div', { class: 'flex justify-end gap-2' },
      el('button', {
        type: 'button',
        class: 'btn-icon',
        title: promo.is_active ? 'Вимкнути' : 'Увімкнути',
        'aria-label': `${promo.is_active ? 'Вимкнути' : 'Увімкнути'} код ${promo.code}`,
        onClick: (event) => toggleActive(promo, event.currentTarget),
      }, icon('power', 'text-lg')),
      el('button', {
        type: 'button',
        class: 'btn-icon text-red-700 dark:text-red-400',
        'aria-label': `Видалити код ${promo.code}`,
        onClick: () => deletePromo(promo),
      }, icon('trash', 'text-lg'))),
  },
]

async function loadPromos(page = currentPage) {
  currentPage = page
  rememberPage(page)
  controller?.abort()
  controller = new AbortController()
  renderLineSkeletons(list, 4)
  try {
    const data = await apiRequest('/api/v1/admin/promos', { auth: true, query: { page, size: 10 }, signal: controller.signal })
    if (data.items.length === 0 && data.total > 0) {
      loadPromos(data.pages)      // видалили останній запис сторінки: показуємо останню наявну
      return
    }
    totalLabel.textContent = data.total
    renderPagination(pagination, data, loadPromos)
    if (data.items.length === 0) {
      renderEmpty(list, { iconName: 'ticket', title: 'Промокодів ще немає', text: 'Створіть перший код у формі вище.' })
      return
    }
    doneLoading(list)
    list.replaceChildren(el('div', { class: 'table-wrap' }, dataTable(COLUMNS, data.items, 'Промокоди')))
  } catch (error) {
    if (isAbort(error)) return
    if (error.status !== 401) renderError(list, error, () => loadPromos(page))
  }
}

async function toggleActive(promo, button) {
  button.disabled = true
  try {
    await apiRequest(`/api/v1/admin/promos/${promo.id}`, { method: 'PATCH', auth: true, body: { is_active: !promo.is_active } })
    showToast(promo.is_active ? `Код ${promo.code} вимкнено.` : `Код ${promo.code} увімкнено.`)
    loadPromos()
  } catch (error) {
    button.disabled = false
    if (error.status !== 401) showToast(error.message, 'error')
  }
}

async function deletePromo(promo) {
  if (!await confirmDialog({
    title: `Видалити код ${promo.code}?`,
    text: 'Замовлення, де його вже застосовано, збережуть свою знижку.',
    confirmLabel: 'Видалити',
  })) return
  try {
    await apiRequest(`/api/v1/admin/promos/${promo.id}`, { method: 'DELETE', auth: true })
    showToast(`Код ${promo.code} видалено.`)
    loadPromos()
  } catch (error) {
    if (error.status !== 401) showToast(error.message, 'error')
  }
}

addForm.addEventListener('submit', async (event) => {
  event.preventDefault()
  if (!validateForm(addForm, PROMO_RULES)) return
  const expires = fieldValue(addForm, 'expires_at')
  const body = {
    code: fieldValue(addForm, 'code'),
    discount_type: fieldValue(addForm, 'discount_type'),
    value: Number(fieldValue(addForm, 'value')),
    min_total: optionalNumber(fieldValue(addForm, 'min_total')) ?? 0,
    max_uses: optionalNumber(fieldValue(addForm, 'max_uses')),
    // datetime-local дає місцевий час без пояса; toISOString() переводить його в UTC, як зберігає сервер
    expires_at: expires ? new Date(expires).toISOString() : null,
    first_order_only: addForm.elements.first_order_only.checked,
    description: fieldValue(addForm, 'description'),
  }
  const done = setBusy(addForm.querySelector('button[type=submit]'), 'Створюємо…')
  try {
    const created = await apiRequest('/api/v1/admin/promos', { method: 'POST', auth: true, body })
    addForm.reset()
    showToast(`Код ${created.code} створено.`)
    loadPromos(1)
  } catch (error) {
    if (error.status === 409) showFieldError(addForm, 'code', error.message)
    else showServerErrors(addForm, error)
  } finally {
    done()
  }
})

if (initAdminPage('promos')) loadPromos()
