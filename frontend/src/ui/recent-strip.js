// Стрічка «Нещодавно переглянуті» на сторінках товару й каталогу. Запитів до API немає:
// все береться зі store/recent.js (localStorage), тому стрічка з'являється миттєво.
// slot — елемент #recent; excludeId — товар, який відкрито зараз (на каталозі undefined).
import { MAX_RECENT, clearRecent, getRecent } from '../store/recent.js'
import { el, icon, render } from './dom.js'
import { formatPrice } from './format.js'
import { productImage } from './product-card.js'

/** Компактна картка: фото, назва й ціна. Уся картка — одне посилання, щоб до неї легко дістатись Tab-ом. */
function recentCard(item) {
  return el('li', { class: 'w-44 shrink-0 snap-start sm:w-52' },
    el('a', { href: `/product.html?id=${item.id}`, class: 'pcard h-full' },
      el('div', { class: 'pcard-media' }, productImage({ name: item.name, image_url: item.image_url, category: { name: item.category_name } })),
      el('div', { class: 'flex flex-1 flex-col gap-1 p-3' },
        el('p', { class: 'line-clamp-2 text-sm font-semibold leading-snug' }, item.name),
        el('p', { class: 'mt-auto pt-1 font-semibold tabular-nums' }, formatPrice(item.price)))))
}

export function mountRecentStrip(slot, { excludeId } = {}) {
  function draw() {
    // Поточний товар у стрічці не показуємо: людина й так на його сторінці
    const items = getRecent().filter((item) => item.id !== excludeId)
    if (items.length === 0) {
      slot.hidden = true
      slot.replaceChildren()
      return
    }
    slot.hidden = false
    render(slot,
      el('div', { class: 'mb-5 flex flex-wrap items-end justify-between gap-3' },
        el('h2', { class: 'block-title' }, 'Нещодавно переглянуті'),
        el('button', { type: 'button', class: 'btn btn-secondary min-h-11', onClick: clearRecent },
          icon('trash'), 'Очистити')),
      // tabindex="0": блок прокручується, тож і з клавіатури його можна гортати стрілками
      el('ul', {
        class: 'flex snap-x snap-mandatory gap-4 overflow-x-auto pb-3',
        tabindex: '0',
        'aria-label': `Нещодавно переглянуті товари, до ${MAX_RECENT} штук`,
      }, items.map(recentCard)))
  }

  function onChange() {
    if (!slot.isConnected) {
      window.removeEventListener('recent:changed', onChange)
      window.removeEventListener('storage', onChange)
      return
    }
    draw()
  }
  window.addEventListener('recent:changed', onChange)
  window.addEventListener('storage', onChange)   // зміна в іншій вкладці
  draw()
}
