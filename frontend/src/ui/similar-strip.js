// Стрічка «Схожі товари» під відгуками на сторінці товару.
// slot — елемент #similar (прихований, поки порожній); productId — відкритий товар.
// Малюємо ту саму productCard, що й у каталозі, тож серце, «У кошик» і «Порівняти» працюють без додаткового коду.
import { apiRequest } from '../api/client.js'
import { loadWishlist } from '../store/wishlist.js'
import { el, render } from './dom.js'
import { productCard } from './product-card.js'

const SIMILAR_LIMIT = 4     // рівно один ряд карток на широкому екрані

// Запит, який зараз іде. Якщо сторінку перемалювали й стрічку змонтовано знову, старий запит скасовуємо:
// його запізніла відповідь не повинна підмінити собою схожі товари вже іншого товару
let current = null

export async function mountSimilarStrip(slot, { productId }) {
  current?.abort()
  const controller = new AbortController()
  current = controller
  slot.hidden = true

  try {
    // Спершу список бажань: інакше серця на картках намалювались би порожніми. Гостю це нічого не коштує
    await loadWishlist()
    const items = await apiRequest(`/api/v1/products/${productId}/similar`, {
      query: { limit: SIMILAR_LIMIT },
      signal: controller.signal,
    })
    // Відповідь у форматі API v2 (з category і rating), тож productCard отримує все потрібне
    if (controller.signal.aborted || items.length === 0) return
    render(slot,
      el('h2', { class: 'block-title mb-5' }, 'Схожі товари'),
      el('div', { class: 'catalog-grid' }, items.map(productCard)))
    slot.hidden = false
  } catch {
    // Схожі товари — додаток до сторінки: якщо не завантажились, секція просто лишається прихованою
    // (помилка не показується й не потрапляє в консоль)
  }
}
