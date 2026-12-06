// Стрічка відстеження замовлення: Нове -> В обробці -> Відправлено -> Виконано.
// Дані: GET /api/v1/users/me/orders/{id}/events. Модуль підключає order.js через mountLazy, тому
// будь-яка помилка тут не ламає сторінку замовлення: усе (включно з повтором) відбувається лише всередині блоку.
import { apiRequest } from '../api/client.js'
import { el, icon, render } from './dom.js'
import { formatDateTime } from './format.js'
import { ORDER_STATUSES } from './order-status.js'

// Шлях замовлення без скасування. Скасоване замовлення йде цим шляхом до певного місця й закінчується «Скасовано»
const PATH = ['new', 'processing', 'shipped', 'completed']

/**
 * Із поточного статусу та журналу подій робить список кроків для малювання.
 * state: 'done' — пройдено, 'current' — зараз тут, 'future' — ще очікується, 'cancelled' — замовлення скасовано.
 * Функція не торкається сторінки, тому її можна перевірити окремим тестом (frontend/tests).
 */
export function timelineSteps(status, events) {
  // Останній запис для кожного статусу: якщо замовлення поверталося на «Нове», показуємо найновішу дату
  const latest = {}
  for (const event of events) latest[event.status] = event

  if (status === 'cancelled') {
    // Показуємо лише кроки, які справді були (за журналом), і в кінці «Скасовано»
    const reached = PATH.filter((key) => latest[key]).map((key) => ({ status: key, state: 'done', event: latest[key] }))
    return [...reached, { status: 'cancelled', state: 'cancelled', event: latest.cancelled ?? null }]
  }
  const position = PATH.indexOf(status)
  return PATH.map((key, index) => {
    // Виконане замовлення — це кінець шляху, «поточного» кроку в нього немає (нічого більше не чекаємо)
    let state = 'future'
    if (index < position || (index === position && status === 'completed')) state = 'done'
    else if (index === position) state = 'current'
    return { status: key, state, event: state === 'future' ? null : latest[key] ?? null }
  })
}

// Кружок на лінії: колір не єдиний носій змісту, ще є значок і підпис
function marker(step) {
  const base = 'relative z-10 grid size-8 shrink-0 place-items-center rounded-full'
  if (step.state === 'future') {
    return el('span', { class: `${base} border-2 border-line bg-paper dark:border-line-dark dark:bg-ink` })
  }
  if (step.state === 'cancelled') {
    return el('span', { class: `${base} bg-red-700 text-white dark:bg-red-400 dark:text-ink` }, icon('x', 'text-base'))
  }
  const filled = `${base} bg-gold text-white dark:bg-gold-bright dark:text-ink`
  if (step.state === 'current') {
    return el('span', { class: `${filled} ring-4 ring-gold/25 dark:ring-gold-bright/30` },
      // Пульсація лише коли рух ввімкнено (клас motion-on на <html>) і система не просить зменшити рух
      el('span', { 'aria-hidden': 'true', class: 'absolute inset-0 hidden rounded-full bg-gold/40 motion-reduce:hidden in-[.motion-on]:block in-[.motion-on]:animate-ping' }),
      icon('clock', 'relative text-base'))
  }
  return el('span', { class: filled }, icon('check', 'text-base'))
}

const STATE_TEXT = { done: 'Виконано', current: 'Зараз', future: 'Очікується' }

function stepItem(step, index, steps) {
  const info = ORDER_STATUSES[step.status]
  const isLast = index === steps.length - 1
  const next = steps[index + 1]
  // Лінія до наступного кроку золота, якщо наступний крок уже досягнуто
  const lineColor = next && next.state !== 'future' ? 'bg-gold dark:bg-gold-bright' : 'bg-line dark:bg-line-dark'
  const muted = step.state === 'future'
  return el('li', {
    class: `relative flex gap-4 ${isLast ? '' : 'pb-8'} md:block md:pb-0 md:pr-6`,
    'aria-current': step.state === 'current' ? 'step' : null,
  },
  // Вертикальна лінія на вузьких екранах, горизонтальна на широких
  !isLast && el('span', { 'aria-hidden': 'true', class: `absolute left-4 top-8 -ml-px h-full w-0.5 md:left-8 md:top-4 md:ml-0 md:h-0.5 md:w-full md:-mt-px ${lineColor}` }),
  marker(step),
  el('div', { class: 'min-w-0 md:mt-4' },
    el('p', { class: `font-semibold ${muted ? 'muted' : ''} ${step.state === 'cancelled' ? 'text-red-700 dark:text-red-400' : ''}` },
      info.label,
      // Для «Скасовано» слово в підписі вже є в назві кроку, повторювати його не треба
      step.state !== 'cancelled' && el('span', { class: 'muted ml-2 text-xs font-medium uppercase tracking-wider' }, STATE_TEXT[step.state])),
    step.event && el('p', { class: 'muted mt-1 text-sm tabular-nums' }, formatDateTime(step.event.created_at)),
    step.event && step.event.note && el('p', { class: 'mt-1 text-sm' }, step.event.note)))
}

function heading() {
  return el('h2', { class: 'block-title mb-5' }, 'Відстеження замовлення')
}

function timelineList(order, events) {
  const steps = timelineSteps(order.status, events)
  return el('div', { class: 'card p-6 sm:p-8' }, el('ol', { class: 'md:grid md:grid-flow-col md:auto-cols-fr' }, steps.map(stepItem)))
}

function skeleton() {
  return el('div', { class: 'card space-y-3 p-6', 'aria-hidden': 'true' },
    el('div', { class: 'skeleton h-6 w-1/3' }), el('div', { class: 'skeleton h-16 w-full' }))
}

/** Помилка лише всередині блоку, з повтором: решта сторінки замовлення працює. */
function failure(error, retry) {
  return el('div', { class: 'alert alert-error flex flex-wrap items-center justify-between gap-3', role: 'alert' },
    el('p', {}, error?.message ?? 'Не вдалося завантажити історію замовлення.'),
    el('button', { type: 'button', class: 'btn btn-secondary', onClick: retry }, icon('arrow-clockwise'), 'Спробувати ще'))
}

export function mountOrderTimeline(slot, { order }) {
  // Номер запуску: якщо блок змонтували вдруге, відповідь першого (застарілого) запиту ігнорується
  const run = String((Number(slot.dataset.run) || 0) + 1)
  slot.dataset.run = run

  async function load() {
    render(slot, heading(), skeleton())
    slot.setAttribute('aria-busy', 'true')
    try {
      const events = await apiRequest(`/api/v1/users/me/orders/${order.id}/events`, { auth: true })
      if (slot.dataset.run !== run) return
      render(slot, heading(), timelineList(order, events))
    } catch (error) {
      if (slot.dataset.run !== run) return
      render(slot, heading(), failure(error, load))
    } finally {
      if (slot.dataset.run === run) slot.removeAttribute('aria-busy')
    }
  }
  return load()
}
