// Правила адмінки промокодів, які не залежать від сторінки: перевірка форми, підписи, статус коду.
// Окремий файл без звернень до document, щоб їх можна було перевірити в Node (frontend/tests/promo-rules.test.mjs).
import { custom, integer, length, required } from '../../ui/forms.js'

// Ті самі межі, що на сервері (backend/app/schemas/promo.py)
export const MAX_PERCENT = 90
export const MAX_FIXED = 100_000

const CODE_PATTERN = /^[A-Za-z0-9_-]{3,40}$/

/** Правила форми «Новий промокод»: { поле: [правила] }. Перевіряє validateForm з ui/forms.js. */
export const PROMO_RULES = {
  code: [
    required('Вкажіть код.'),
    custom((value) => CODE_PATTERN.test(value), 'Код: 3–40 символів, лише латиниця, цифри, «-» та «_».'),
  ],
  value: [
    required('Вкажіть розмір знижки.'),
    integer(1, MAX_FIXED),
    // Межа залежить від типу: відсотків не більше 90, гривень не більше 100 000
    custom((value, form) => form.elements.discount_type.value !== 'percent' || Number(value) <= MAX_PERCENT,
      `Відсоток має бути від 1 до ${MAX_PERCENT}.`),
  ],
  min_total: [integer(0, 10_000_000)],
  max_uses: [integer(1, 1_000_000)],
  description: [length(0, 200)],
}

/** Знижка для таблиці: «10 %» або «200 грн». */
export function describeDiscount(promo) {
  return promo.discount_type === 'percent' ? `${promo.value} %` : `${promo.value} грн`
}

/** Час з API (UTC без позначки пояса) у мілісекундах. Без «Z» браузер вважав би його місцевим. */
function toTime(value) {
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`).getTime()
}

/** Стан коду для кольорового значка. Класи записані повністю: Tailwind шукає їх як звичайний текст. */
export function promoStatus(promo, now = Date.now()) {
  if (!promo.is_active) return { label: 'Вимкнено', class: 'bg-stone-200 text-stone-800 dark:bg-stone-800 dark:text-stone-200' }
  if (promo.expires_at && toTime(promo.expires_at) <= now) {
    return { label: 'Термін минув', class: 'bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200' }
  }
  if (promo.max_uses !== null && promo.used_count >= promo.max_uses) {
    return { label: 'Вичерпано', class: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200' }
  }
  return { label: 'Діє', class: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200' }
}

/** «5 / 100» або «3 / без ліміту». */
export function describeUses(promo) {
  return `${promo.used_count} / ${promo.max_uses ?? 'без ліміту'}`
}

/** Порожнє поле означає «без значення» (null), інакше число. Перевірені правилами значення сюди вже доходять. */
export function optionalNumber(text) {
  return text === '' ? null : Number(text)
}
