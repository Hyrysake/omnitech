// Кнопка «Повторити замовлення» на сторінці замовлення (#order-actions у order.html).
// Сервер нічого не створює: він повертає рядки замовлення за сьогоднішніми цінами, а кошик живе в браузері,
// тому товари кладемо в нього самі (addToCart додає до того, що вже лежить у кошику).
import { apiRequest } from '../api/client.js'
import { addToCart } from '../store/cart.js'
import { el, icon, render } from './dom.js'
import { setBusy } from './forms.js'
import { formatPrice } from './format.js'
import { showToast } from './toast.js'

/** Повідомлення про зміну цін: показуємо, лише якщо ціна справді змінилась, з посиланням на кошик. */
function priceNotice(result) {
  return el('div', { class: 'alert alert-info w-full', role: 'status' },
    icon('info', 'mt-0.5 shrink-0 text-xl'),
    el('div', {},
      el('p', {}, `Ціни змінилися: було ${formatPrice(result.previous_total)}, тепер ${formatPrice(result.total)}.`),
      el('a', { href: '/cart.html', class: 'link mt-1 inline-block' }, 'Перейти до кошика')))
}

function errorNotice(message) {
  return el('div', { class: 'alert alert-error w-full', role: 'alert' }, icon('warning-circle', 'mt-0.5 shrink-0 text-xl'), el('p', {}, message))
}

export function mountReorderButton(slot, { order }) {
  const button = el('button', { type: 'button', class: 'btn btn-primary' }, icon('repeat'), 'Повторити замовлення')
  const messages = el('div', { class: 'w-full', 'aria-live': 'polite' })
  render(slot, button, messages)

  button.addEventListener('click', async () => {
    messages.replaceChildren()
    const done = setBusy(button, 'Додаємо…')
    try {
      const result = await apiRequest(`/api/v1/orders/${order.id}/reorder`, { method: 'POST', auth: true })
      for (const item of result.items) addToCart(item.product_id, item.quantity)
      showToast('Товари додано в кошик.')
      if (result.price_changed) messages.append(priceNotice(result))
      else messages.append(el('a', { href: '/cart.html', class: 'link inline-block' }, 'Перейти до кошика'))
    } catch (error) {
      if (error.status !== 401) messages.append(errorNotice(error.message))   // 401: apiRequest уже веде на сторінку входу
    } finally {
      done()      // кнопка знову активна: можна повторити (товари додадуться ще раз) або спробувати після помилки
    }
  })
}
