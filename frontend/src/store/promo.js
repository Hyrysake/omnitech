// Промокод, який покупець застосував у кошику: лише код і розмір знижки для показу.
// sessionStorage, а не localStorage: код може згаснути, тому «пам'ятати вічно» його не варто.
// Остаточно знижку визначає сервер під час оформлення (POST /api/v1/orders з promo_code), а не цей запис.

export const PROMO_KEY = 'omnitech.promo'

/** Застосований код або null. Пошкоджений запис ігноруємо. */
export function getPromo() {
  try {
    const promo = JSON.parse(sessionStorage.getItem(PROMO_KEY))
    return typeof promo?.code === 'string' && Number.isInteger(promo.discount) && promo.discount >= 0 ? promo : null
  } catch {
    return null
  }
}

/** Запам'ятовує код і повідомляє сторінку (подія promo:changed), щоб оновились суми. */
export function setPromo({ code, discount }) {
  sessionStorage.setItem(PROMO_KEY, JSON.stringify({ code, discount }))
  window.dispatchEvent(new Event('promo:changed'))
}

export function clearPromo() {
  sessionStorage.removeItem(PROMO_KEY)
  window.dispatchEvent(new Event('promo:changed'))
}
