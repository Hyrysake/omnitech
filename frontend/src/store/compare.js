// Список товарів для порівняння в браузері (localStorage): лише номери, до чотирьох штук.
// Назви, ціни й рейтинги сторінка порівняння щоразу бере з API, тож застарілих даних тут немає.
// Модуль не торкається document, тому його можна перевіряти в Node (frontend/tests/compare-store.test.mjs).

export const COMPARE_KEY = 'omnitech.compare'
export const MAX_COMPARE = 4    // стільки колонок ще читаються поруч, а на телефоні таблиця й так гортається вбік

/** Номери товарів для порівняння. Пошкоджені й повторені номери відкидаємо. */
export function getCompare() {
  try {
    const ids = JSON.parse(localStorage.getItem(COMPARE_KEY))
    if (!Array.isArray(ids)) return []
    const valid = ids.filter((id, index) => Number.isInteger(id) && id > 0 && ids.indexOf(id) === index)
    return valid.slice(0, MAX_COMPARE)
  } catch {
    return []
  }
}

/** Зберігає список і повідомляє сторінку (подія compare:changed), щоб кнопки й лічильники оновились. */
function save(ids) {
  try {
    if (ids.length === 0) localStorage.removeItem(COMPARE_KEY)
    else localStorage.setItem(COMPARE_KEY, JSON.stringify(ids))
  } catch {
    // Сховище недоступне: порівняння цього разу не збережеться, але сайт працює далі
  }
  window.dispatchEvent(new Event('compare:changed'))
}

export function isInCompare(id) {
  return getCompare().includes(id)
}

/**
 * Додає товар у порівняння або прибирає, якщо він уже там.
 * Повертає { ok, reason, inList }: reason === 'full', коли вже є 4 товари й додати п'ятий не можна.
 */
export function toggleCompare(id) {
  if (!Number.isInteger(id) || id <= 0) return { ok: false, reason: null, inList: false }
  const ids = getCompare()
  if (ids.includes(id)) {
    save(ids.filter((item) => item !== id))
    return { ok: true, reason: null, inList: false }
  }
  if (ids.length >= MAX_COMPARE) return { ok: false, reason: 'full', inList: false }
  save([...ids, id])
  return { ok: true, reason: null, inList: true }
}

export function removeFromCompare(id) {
  save(getCompare().filter((item) => item !== id))
}

export function clearCompare() {
  save([])
}
