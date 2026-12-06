// ЗАГЛУШКА бази lab09-base. Справжній файл напише 3-andrii і замінить цей цілком.
// Адмінка промокодів: /api/v1/admin/promos (список, створення, вимкнення, видалення).
import { initAdminPage } from '../../layout/admin.js'
import { byId, el, render } from '../../ui/dom.js'

if (initAdminPage('promos')) render(byId('list'), el('p', { class: 'card muted px-6 py-10 text-center' }, 'Керування промокодами буде додано.'))
