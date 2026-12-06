// ЗАГЛУШКА бази lab09-base. Справжній файл напише 2-stanislav і замінить цей цілком.
// Порівняння товарів: id беруться зі store/compare.js, дані — GET /api/v1/products/compare?ids=1,2,3.
import { initPage } from '../layout/page.js'
import { byId, el, render } from '../ui/dom.js'

initPage({ active: 'compare' })
render(byId('compare'), el('p', { class: 'card muted px-6 py-10 text-center' }, 'Порівняння товарів буде додано.'))
