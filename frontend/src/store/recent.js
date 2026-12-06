// Нещодавно переглянуті товари в браузері (localStorage). Сервер про це нічого не знає:
// список потрібен лише цьому покупцю, тож окрема таблиця й запити були б зайвими.
// product.js викликає trackView(product) після завантаження товару; стрічку малює ui/recent-strip.js.
// Модуль не торкається document, тому його можна перевіряти в Node (frontend/tests/recent-store.test.mjs).

export const RECENT_KEY = 'omnitech.recent'
export const MAX_RECENT = 8     // більше в стрічці не вміщається, а старі перегляди вже нікому не потрібні

/**
 * Перевіряє один запис зі сховища. localStorage може змінити кожен (розширення, ручна правка),
 * тому довіряємо лише записам правильної форми; повертаємо «чистий» об'єкт без зайвих полів.
 */
function cleanEntry(item) {
  if (!Number.isInteger(item?.id) || item.id <= 0) return null
  if (typeof item.name !== 'string' || item.name === '') return null
  if (typeof item.price !== 'number' || !Number.isFinite(item.price)) return null
  return {
    id: item.id,
    name: item.name,
    price: item.price,
    image_url: typeof item.image_url === 'string' ? item.image_url : '',
    category_name: typeof item.category_name === 'string' ? item.category_name : '',
  }
}

/** Список переглянутих товарів, найновіші першими. Пошкоджений запис дає порожній список. */
export function getRecent() {
  try {
    const items = JSON.parse(localStorage.getItem(RECENT_KEY))
    if (!Array.isArray(items)) return []
    return items.map(cleanEntry).filter(Boolean).slice(0, MAX_RECENT)
  } catch {
    return []
  }
}

/** Зберігає список і повідомляє сторінку (подія recent:changed), щоб стрічка перемалювалась. */
function save(items) {
  try {
    if (items.length === 0) localStorage.removeItem(RECENT_KEY)
    else localStorage.setItem(RECENT_KEY, JSON.stringify(items))
  } catch {
    // Сховище переповнене або вимкнене (приватний режим): стрічка просто не збережеться, сайт працює далі
  }
  window.dispatchEvent(new Event('recent:changed'))
}

/**
 * Запам'ятовує перегляд товару (товар у форматі API v2). Повторний перегляд переносить товар
 * на початок і оновлює ціну та назву: вони могли змінитися відтоді.
 */
export function trackView(product) {
  const entry = cleanEntry({
    id: product?.id,
    name: product?.name,
    price: product?.price,
    image_url: product?.image_url,
    category_name: product?.category?.name,
  })
  if (!entry) return
  const others = getRecent().filter((item) => item.id !== entry.id)
  save([entry, ...others].slice(0, MAX_RECENT))
}

/** Прибирає один товар зі списку. */
export function removeRecent(id) {
  save(getRecent().filter((item) => item.id !== id))
}

/** Очищає весь список. */
export function clearRecent() {
  save([])
}
