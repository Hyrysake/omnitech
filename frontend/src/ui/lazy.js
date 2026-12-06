// Підключає необов'язкові частини сторінок (схожі товари, промокод, дзвіночок…) лише коли вони потрібні.
// Чому окремий помічник: частина команди пише ці модулі окремо. Якщо в одному з них помилка, решта сторінки
// (кошик, оформлення, картка товару) усе одно має працювати, а помилка має бути видна в консолі.
//
//   mountLazy(() => import('../ui/similar-strip.js'), 'mountSimilarStrip', slot, { productId })
//
// load — функція з import() (шлях має бути рядком, інакше Vite не знайде файл); name — ім'я експорту; решта — аргументи.
export async function mountLazy(load, name, slot, options) {
  if (!slot) return
  try {
    const module = await load()
    await module[name](slot, options)
  } catch (error) {
    console.error(`[omnitech] «${name}» не вдалося підключити:`, error)
  }
}
