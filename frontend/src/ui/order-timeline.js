// ЗАГЛУШКА бази lab09-base. Справжній файл напише 1-nazar і замінить цей цілком.
// Стрічка відстеження замовлення: slot — елемент #order-timeline на order.html; order — замовлення з API (id, status, created_at…).
// Базова сторінка вже підключає цей модуль через mountLazy (src/ui/lazy.js), тож ім'я експорту й аргументи НЕ змінюються.

export function mountOrderTimeline(slot, { order }) {}
