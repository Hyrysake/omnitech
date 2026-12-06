// Сповіщення користувача: GET /api/v1/notifications (потрібен вхід).
// Непрочитані виділені золотою крапкою й жирним, клік відкриває замовлення і позначає сповіщення прочитаним.
import { apiRequest } from '../api/client.js'
import { requireUser } from '../auth/guards.js'
import { initPage } from '../layout/page.js'
import { byId, el, icon, render } from '../ui/dom.js'
import { formatDateTime, plural } from '../ui/format.js'
import { pageFromUrl, rememberPage, renderPagination } from '../ui/pagination.js'
import { doneLoading, renderEmpty, renderError, renderLineSkeletons } from '../ui/states.js'
import { showToast } from '../ui/toast.js'

initPage({ active: 'notifications' })
const bar = byId('notifications-bar')
const list = byId('notifications')
const pagination = byId('pagination')
const status = byId('notifications-status')

let unreadOnly = false      // вибраний фільтр
let current = 1             // відкрита сторінка

/** Дзвіночок у шапці слухає цю подію й одразу перераховує непрочитані. */
function announceChange(message) {
  window.dispatchEvent(new CustomEvent('notifications:changed'))
  if (message) status.textContent = message
}

async function markRead(item) {
  if (item.is_read) return
  try {
    await apiRequest(`/api/v1/notifications/${item.id}/read`, { method: 'POST', auth: true })
    item.is_read = true
    announceChange()
  } catch {
    // Не вдалося позначити: не блокуємо перехід до замовлення, дзвіночок виправиться при наступному оновленні
  }
}

async function openItem(event, item) {
  if (item.is_read) return                       // звичайне посилання, нічого робити не треба
  // Ctrl/Shift/середня кнопка відкривають нову вкладку: позначаємо, але перехід лишаємо браузеру
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) {
    markRead(item)
    return
  }
  event.preventDefault()
  const href = event.currentTarget.href          // після await браузер вже скидає currentTarget, тому беремо адресу заздалегідь
  await markRead(item)                           // спершу «прочитано», потім перехід (інакше запит міг би обірватись)
  location.assign(href)
}

async function removeItem(item) {
  try {
    await apiRequest(`/api/v1/notifications/${item.id}`, { method: 'DELETE', auth: true })
    announceChange('Сповіщення видалено.')
    await load(current, { quiet: true })
  } catch (error) {
    showToast(error.message, 'error')
  }
}

async function readAll() {
  try {
    const result = await apiRequest('/api/v1/notifications/read-all', { method: 'POST', auth: true })
    announceChange(`Прочитаними позначено: ${result.updated}.`)
    await load(current, { quiet: true })
  } catch (error) {
    showToast(error.message, 'error')
  }
}

function setFilter(value) {
  unreadOnly = value
  load(1)
}

function filterButton(label, value) {
  const selected = unreadOnly === value
  return el('button', {
    type: 'button',
    class: `pill ${selected ? 'pill-ink' : 'pill-ghost'}`,
    'aria-pressed': String(selected),
    onClick: () => setFilter(value),
  }, label)
}

function drawBar(data) {
  render(bar,
    el('div', { class: 'flex flex-wrap gap-2', role: 'group', 'aria-label': 'Фільтр сповіщень' },
      filterButton('Усі', false), filterButton('Непрочитані', true)),
    el('button', { type: 'button', class: 'btn btn-secondary', onClick: readAll, disabled: data.total === 0 },
      icon('checks'), 'Позначити всі прочитаними'))
}

function notificationRow(item) {
  const unread = !item.is_read
  const text = el('div', { class: 'min-w-0 flex-1' },
    el('p', { class: `${unread ? 'font-bold' : 'font-medium'} flex items-center gap-3` },
      // Крапка лише прикраса: стан «нове» читається з тексту для екранних читалок.
      // Для прочитаних місце під крапку лишається порожнім, щоб заголовки стояли в один рядок
      el('span', { 'aria-hidden': 'true', class: `size-2.5 shrink-0 rounded-full ${unread ? 'bg-gold-loud' : ''}` }),
      unread && el('span', { class: 'sr-only' }, 'Нове: '),
      el('span', { class: 'min-w-0' }, item.title)),
    item.body && el('p', { class: `muted mt-1 text-sm pl-[1.375rem]` }, item.body),
    el('p', { class: `muted mt-1 text-xs tabular-nums pl-[1.375rem]` }, formatDateTime(item.created_at)))

  // Із замовленням — посилання на нього; без нього (системне сповіщення) — кнопка «Прочитано»
  const main = item.order_id
    ? el('a', {
      href: `/order.html?id=${item.order_id}`,
      class: 'flex min-w-0 flex-1 items-center gap-4 rounded-lg p-5 sm:p-6',
      onClick: (event) => openItem(event, item),
    }, text, icon('caret-right', 'muted text-xl'))
    : el('div', { class: 'flex min-w-0 flex-1 items-center gap-4 p-5 sm:p-6' }, text,
      unread && el('button', { type: 'button', class: 'btn btn-secondary', onClick: async () => { await markRead(item); load(current, { quiet: true }) } }, 'Прочитано'))

  return el('li', { class: 'card row-card flex items-center' },
    main,
    el('button', {
      type: 'button',
      class: 'btn-icon mr-3 shrink-0',
      'aria-label': `Видалити сповіщення: ${item.title}`,
      onClick: () => removeItem(item),
    }, icon('trash', 'text-xl')))
}

async function load(page = 1, { quiet = false } = {}) {
  current = page
  rememberPage(page)
  if (!quiet) renderLineSkeletons(list, 3)
  try {
    const data = await apiRequest('/api/v1/notifications', { auth: true, query: { page, size: 10, unread: unreadOnly ? 'true' : '' } })
    if (data.items.length === 0 && data.total > 0) return load(data.pages, { quiet })   // такої сторінки вже немає
    drawBar(data)
    renderPagination(pagination, data, (n) => load(n))
    if (data.total === 0) {
      renderEmpty(list, {
        iconName: 'bell',
        title: unreadOnly ? 'Непрочитаних немає' : 'Сповіщень поки немає',
        text: unreadOnly ? 'Усе прочитано.' : 'Тут з’являться новини про ваші замовлення: оформлення й зміна статусу.',
        action: !unreadOnly && el('a', { href: '/catalog.html', class: 'btn btn-primary' }, 'До каталогу'),
      })
      return
    }
    doneLoading(list)
    render(list, el('ul', { class: 'space-y-3' }, data.items.map(notificationRow)))
    const unread = data.items.filter((item) => !item.is_read).length
    if (!quiet && unread > 0) status.textContent = `На сторінці ${unread} ${plural(unread, ['непрочитане', 'непрочитані', 'непрочитаних'])}.`
  } catch (error) {
    if (error.status !== 401) renderError(list, error, () => load(page))
  }
}

if (requireUser()) load(pageFromUrl())
