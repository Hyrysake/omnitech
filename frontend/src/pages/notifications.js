// ЗАГЛУШКА бази lab09-base. Справжній файл напише 1-nazar і замінить цей цілком.
// Сповіщення користувача: GET /api/v1/notifications (потрібен вхід).
import { requireUser } from '../auth/guards.js'
import { initPage } from '../layout/page.js'
import { byId, el, render } from '../ui/dom.js'

initPage({ active: 'notifications' })
if (requireUser()) render(byId('notifications'), el('p', { class: 'card muted px-6 py-10 text-center' }, 'Сповіщення буде додано.'))
