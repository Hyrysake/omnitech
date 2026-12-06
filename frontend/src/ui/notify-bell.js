// Дзвіночок сповіщень у шапці з числом непрочитаних.
// Шапка перемальовується (наприклад, при зміні кошика), і mountNotifyBell викликається щоразу знову на НОВОМУ
// порожньому елементі. Тому стан (число, таймер, слухачі) живе в модулі лише в одному екземплярі:
// інакше після кожної зміни кошика з'являвся б ще один таймер і ще один запит.
import { apiRequest } from '../api/client.js'
import { getToken } from '../auth/session.js'
import { el, icon, render } from './dom.js'

const POLL_MS = 60_000          // як часто питати сервер, поки вкладка відкрита
const MIN_GAP_MS = 10_000       // не частіше: перемальовування шапки не має сипати запитами

let currentSlot = null          // елемент, у який малюємо зараз (старі елементи шапки вже відключені від сторінки)
let count = 0
let lastFetch = 0
let timer = null
let stopped = false             // після 401 більше не питаємо (токен недійсний)
let listening = false

/** Текст у значку: 0 нічого не показує, від 100 — «99+» (як на кошику). */
export function badgeText(value) {
  if (!(value > 0)) return ''
  return value > 99 ? '99+' : String(value)
}

/** Підпис для екранних читалок: колір і число самі по собі нічого не кажуть. */
export function bellLabel(value) {
  return value > 0 ? `Сповіщення: ${value > 99 ? '99+' : value} нових` : 'Сповіщення'
}

function draw() {
  if (!currentSlot || !currentSlot.isConnected) return
  const active = location.pathname === '/notifications.html'
  render(currentSlot, el('a', {
    href: '/notifications.html',
    class: `btn-icon relative ${active ? 'bg-coal/5 dark:bg-white/10' : ''}`,
    'aria-label': bellLabel(count),
    'aria-current': active ? 'page' : null,
  },
  icon(count > 0 ? 'bell-ringing' : 'bell', 'text-xl'),
  count > 0 && el('span', {
    class: 'absolute right-0 top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-gold-loud px-1 text-[11px] font-semibold leading-none text-ink tabular-nums',
  }, badgeText(count))))
}

/** Питає сервер, скільки сповіщень не прочитано. Помилки мовчки ігноруємо: дзвіночок не критичний. */
async function refresh({ force = false } = {}) {
  if (stopped) return
  if (!force && Date.now() - lastFetch < MIN_GAP_MS) return
  // Без токена запит усе одно закінчився б 401 (і червоним рядком у консолі), тож не надсилаємо його
  if (!getToken()) {
    stop()
    return
  }
  lastFetch = Date.now()
  try {
    // 'optional': при 401 apiRequest не відправляє на сторінку входу (звичайний auth: true так би зробив з будь-якої сторінки)
    const data = await apiRequest('/api/v1/notifications/unread-count', { auth: 'optional' })
    count = Number(data?.count) || 0
    draw()
  } catch (error) {
    if (error.status === 401) stop()
  }
}

function stop() {
  stopped = true
  clearInterval(timer)
  timer = null
}

function startOnce() {
  if (listening) return
  listening = true
  timer = setInterval(() => {
    if (document.visibilityState === 'visible') refresh({ force: true })
  }, POLL_MS)
  // Сторінка сповіщень повідомляє про зміни (прочитано, видалено): число оновлюємо одразу
  window.addEventListener('notifications:changed', () => refresh({ force: true }))
  // Повернулися на вкладку після паузи: дані могли застаріти
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') refresh()
  })
}

export function mountNotifyBell(slot, { user }) {
  if (!user) return
  currentSlot = slot
  draw()                       // одразу останнє відоме число: шапка не мигає нулем після перемальовування
  startOnce()
  refresh()
}
