// Кнопка «Порівняти». Її беруть дві сторінки, тож у слоті два вигляди:
//  - картка товару (слот має атрибут data-compare-slot): маленька кругла кнопка зі значком терезів;
//  - сторінка товару (слот #compare-slot): кнопка з підписом і посилання «Порівняння (N)» на сторінку порівняння.
// Стан береться зі store/compare.js; кнопка не перемальовується, а лише міняє атрибути:
// інакше після натискання Enter клавіатурний фокус зник би.
import { MAX_COMPARE, getCompare, toggleCompare } from '../store/compare.js'
import { el, icon, render } from './dom.js'
import { showToast } from './toast.js'

export function mountCompareButton(slot, product) {
  const onProductPage = slot.id === 'compare-slot'
  const button = el('button', {
    type: 'button',
    class: onProductPage ? 'btn btn-secondary' : 'btn-icon',
    'aria-label': onProductPage ? null : `Порівняти: ${product.name}`,
    onClick: () => {
      const result = toggleCompare(product.id)
      if (result.reason === 'full') showToast(`Можна порівняти не більше ${MAX_COMPARE} товарів.`, 'info')
    },
  })
  const counter = el('a', { href: '/compare.html', class: 'muted text-sm underline-offset-4 hover:underline', hidden: true })

  /** Показує, чи товар у порівнянні: стан читає і скрінрідер (aria-pressed), і той, хто не бачить кольору. */
  function sync() {
    const ids = getCompare()
    const inList = ids.includes(product.id)
    button.setAttribute('aria-pressed', String(inList))
    button.title = inList ? 'У порівнянні (натисніть, щоб прибрати)' : 'Порівняти'
    const mark = icon(inList ? 'check' : 'scales', onProductPage ? 'text-lg' : 'text-xl')
    render(button, mark, onProductPage ? 'Порівняти' : null)
    // Золотий колір значка: стан видно й без підказки (значок також міняється з терезів на галочку)
    button.classList.toggle('text-gold', inList)
    button.classList.toggle('dark:text-gold-bright', inList)
    counter.hidden = ids.length === 0
    counter.textContent = `У порівнянні: ${ids.length} з ${MAX_COMPARE}. Відкрити`
  }

  // Слот могли перемалювати, а виклик повторитись: render() замінює вміст, тож дублів кнопки немає
  slot.replaceChildren()
  if (onProductPage) {
    slot.classList.add('flex', 'flex-wrap', 'items-center', 'gap-x-4', 'gap-y-2')
    render(slot, button, counter)
  } else {
    render(slot, el('span', { class: 'block rounded-full bg-card/85 backdrop-blur dark:bg-coal/85' }, button))
  }
  sync()

  // Кнопок на сторінці багато (картка = одна), тому слухач сам знімається, коли картку прибрали зі сторінки
  function onChange() {
    if (!slot.isConnected) {
      window.removeEventListener('compare:changed', onChange)
      window.removeEventListener('storage', onChange)
      return
    }
    sync()
  }
  window.addEventListener('compare:changed', onChange)
  window.addEventListener('storage', onChange)   // зміна в іншій вкладці
}
