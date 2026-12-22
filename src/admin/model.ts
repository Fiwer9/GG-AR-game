import { prose } from "../typography"
import { categories } from "../categories"
import { feature } from "../api/client"
export type Row = Record<string, unknown>
export type Section = {
  path: string
  title: string
  group: string
  columns: string
  fields?: string
  remove?: boolean
  period?: boolean
  paged?: boolean
  filters?: string
  csv?: boolean
}
export const names: Record<string, string> = {
  manager: "Руководитель",
  employees_count: "Сотрудников",
  parent_department: "Вышестоящий отдел",
  visit_id: "Номер визита",
  label: "Приз",
  weight: "Вес",
  awarded: "Выдано",
  quantity_limit: "Лимит",
  id: "Номер",
  name: "Название",
  title: "Название",
  description: "Описание",
  user_id: "Номер сотрудника",
  first_name: "Имя",
  last_name: "Фамилия",
  patronymic: "Отчество",
  full_name: "Сотрудник",
  email: "Почта",
  password: "Пароль",
  role: "Роль",
  office_id: "Номер офиса",
  department_id: "Номер отдела",
  manager_id: "Номер руководителя",
  manager_name: "Руководитель",
  office: "Офис",
  office_name: "Офис",
  department: "Отдел",
  department_name: "Отдел",
  is_active: "Активен",
  address: "Адрес",
  timezone: "Часовой пояс IANA",
  floor: "Этаж",
  zone_name: "Зона",
  regenerate_qr: "Заменить QR",
  qr_code: "QR",
  active: "Активен",
  last_seen: "Последний запрос",
  lifecycle: "Статус игры",
  task_type: "Тип задания",
  reward_coins: "Награда",
  required_days: "Дней",
  category: "Категория",
  price: "Цена",
  image_url: "Ссылка на изображение",
  stock: "Остаток",
  required: "Требуется",
  condition: "Название условия (текст)",
  revision: "Версия остатка",
  metric: "Показатель",
  amount: "Сумма со знаком",
  reason: "Основание",
  date_from: "С",
  date_to: "По",
  work_date: "Дата",
  attendance_status: "Посещаемость",
  absence_reason: "Причина",
  is_workday: "Рабочий день",
  planned_start: "Начало",
  planned_end: "Конец",
  check_in_at: "Вход",
  check_out_at: "Выход",
  status: "Статус",
  delivery_status: "Выдача",
  prize: "Приз",
  prize_label: "Приз",
  price_paid: "Цена",
  spin_id: "Номер вращения",
  admin_id: "Номер администратора",
  action: "Действие",
  created_at: "Создано",
  target_type: "Объект",
  target_id: "Номер объекта",
  occurred_at: "Время",
  duration_seconds: "Секунды",
  visits_count: "Визиты",
  participation_days: "Дни участия",
  tasks_completed: "Задания",
  coins_earned: "Начислено",
  coins_spent: "Потрачено",
  date: "Дата",
  day: "День",
  dau: "Активных",
  attendance_percent: "Посещаемость, %",
  self_registration_enabled: "Саморегистрация",
  daily_game_coin_limit: "Лимит за день",
  rewards: "Награды",
  cooldown_days: "Интервалы повтора",
  fortune_wheel: "Колесо",
  game_point_ids: "Номера точек по порядку через запятую",
  point_id: "Номер точки",
  q: "Имя или почта",
  balance: "Баланс",
  shop_item_id: "Номер товара",
  acquired_at: "Получено",
  is_equipped: "Применено",
  game_points: "Точки",
  questions: "Вопросы",
  presentation: "AR-сцена",
  repeat_rule: "Правила повторения",
  transaction_type: "Операция",
  inventory_item_id: "Номер предмета",
  task_title: "Задание",
  coins_awarded: "Награда",
  assigned_at: "Назначено",
  progress: "Прогресс",
  remaining: "В наличии",
  limit: "Лимит",
  version: "Версия",
  actor_id: "Автор",
  record_status: "Запись",
  office_time_seconds: "Время в офисе, с",
  spins: "Вращения",
  prices: "Цены попыток",
  require_office_presence: "Требуется присутствие в офисе",
  daily_limit_reset: "Сброс дневного лимита",
  price_resets_at: "Сброс цены",
  resets_at: "Обновление попыток",
  remaining_stock: "Остаток на складе",
  first_action_bonus_received: "Бонус за первое действие получен",
  managed_departments: "Подчинённые отделы",
  is_new_participation_day: "Новый день участия",
  answers: "Ответы",
  result: "Результат",
  assignment: "Назначение",
  visit: "Посещение",
  inventory_item: "Предмет",
  route_step_number: "Номер этапа",
  question_id: "Номер вопроса",
  option_id: "Номер варианта",
  selected_option_id: "Выбранный вариант",
  correct_option_id: "Правильный вариант",
  step: "Этап",
  points: "Точки",
  route_completed: "Маршрут завершён",
  completed_steps: "Пройдено этапов",
  total_steps: "Всего этапов",
  next_point: "Следующая точка",
  kind: "Вид",
  details: "Подробности",
  old: "Было",
  new: "Стало",
  is_owned: "Уже куплено",
  can_purchase: "Можно купить",
  actor_name: "Автор",
  admin_name: "Администратор",
  user_name: "Сотрудник",
  location: "Расположение",
  purchases: "Покупки",
  paid_purchases: "Покупки за коины",
  items_purchased: "Приобретено товаров",
  digital_purchases: "Покупки цифровых товаров",
  physical_purchases: "Покупки мерча",
  coins_earned_total: "Всего заработано коинов",
  coins_spent_total: "Всего потрачено коинов",
  office_visits: "Посещения офиса",
  attended_days: "Дней в офисе",
  eligible_days: "Учитываемые рабочие дни",
  missed_weeks: "Пропущено недель",
  penalty_coins: "Списано за пропуски",
  refunded_coins: "Возвращено коинов",
  game_time_seconds: "Время в игре, с",
  fortune_wheel_spins: "Вращения колеса",
  fortune_wheel_coins_spent: "Потрачено на вращения",
  fortune_wheel_coins_won: "Выиграно коинов",
  fortune_wheel_items_won: "Выиграно предметов",
  fortune_wheel_physical_prizes: "Выиграно физических призов",
  coins_won: "Выиграно коинов",
  physical_prizes: "Физические призы",
  milestone_rewards: "Бонусы за дни участия",
  milestone_id: "Номер достижения",
  awarded_at: "Дата начисления",
  tasks: "Задания",
  task: "Задание",
  task_id: "Номер задания",
  game_point_id: "Номер игровой точки",
  game_point: "Игровая точка",
  link_active: "Привязка активна",
  result_status: "Итог задания",
  completed_at: "Дата завершения",
  score: "Результат",
  total_questions: "Всего вопросов",
  question_type: "Тип вопроса",
  options: "Ответы",
  text: "Текст",
  is_correct: "Верный ответ",
  position: "Порядок",
  assignments_count: "Сколько раз назначено",
  assignment_id: "Номер назначения",
  assignments: "Назначенные задания",
  managed_department_ids: "Отделы в управлении",
  is_excused: "Уважительная причина",
  detection_method: "Способ регистрации",
  source_type: "Источник",
  source_id: "Номер источника",
  transactions: "Операции",
  wallet: "Кошелёк",
  currency: "Валюта",
  bonus_awarded: "Начислен бонус",
  reward_requested: "Награда до применения лимита",
  daily_limit_reached: "Лимит исчерпан",
  daily_game_limit: "Дневной лимит игры",
  daily_limit: "Лимит за день",
  daily_limit_remaining: "Осталось до лимита",
  game_coins_earned_today: "Заработано сегодня",
  items: "Записи",
  total: "Всего",
  offset: "Пропущено записей",
  max_completions_per_day: "Выполнений в день",
  theme: "Тема",
  object_id: "Игровой объект",
  effect: "Эффект",
  show_avatar: "Показывать аватар",
  stages: "Этапы",
  hint: "Подсказка",
  instruction: "Инструкция",
  ar_avatar: "Игровой аватар",
  avatar_url: "Фотография",
  equipped_items: "Используемые предметы",
  character: "Персонаж",
  face: "Внешность",
  outfit: "Одежда",
  slot: "Тип предмета",
  must_change_password: "Требуется смена пароля",
  question: "Верный ответ",
  blitz: "Блиц",
  route: "Маршрут",
  other: "Спецзадание",
  blitz_per_correct: "Верный ответ в блице",
  blitz_all_correct_bonus: "Бонус за безошибочный блиц",
  route_step: "Этап маршрута",
  route_completion_bonus: "Бонус за весь маршрут",
  daily_first_action: "Первый успех за день",
  prizes: "Призы",
  section: "Сектор",
  value: "Значение",
  type: "Тип",
  max_spins_per_day: "Попыток в день",
  limit_period: "Период ограничения",
  resets_price: "Сбрасывает цену",
  spin_number: "Номер попытки",
  spun_at: "Время вращения",
  purchase_id: "Номер покупки",
  expires_at: "Действует до",
  metadata: "Подробности",
  changes: "Изменения",
  before: "До изменения",
  after: "После изменения",
  updated_at: "Обновлено",
  target: "Объект",
  actor: "Автор",
  event_metadata: "Сведения о событии",
  request_id: "Номер запроса",
  week_start: "Начало недели",
  weeks: "Недели",
  charged: "Списано",
  refunded_at: "Дата возврата",
  enabled: "Включено",
  start: "Начало",
  end: "Окончание",
  avg_dau: "В среднем активных за день",
}
export const labels: Record<string, string> = {
  ...categories,
  corrected: "Скорректировано",
  failed: "Не выполнено",
  single_choice: "Один вариант ответа",
  male: "Мужской",
  female: "Женский",
  card: "Карточка",
  coin: "Монета",
  marker: "Метка",
  sparkles: "Искры",
  confetti: "Конфетти",
  none: "Без эффекта",
  nothing: "Без выигрыша",
  coins: "Коины",
  shop_item: "Товар",
  year: "Год",
  total: "За всё время",
  task: "Задание",
  route_step: "Этап маршрута",
  first_action: "Первое действие",
  purchase: "Покупка",
  fortune_wheel: "Колесо фортуны",
  user: "Сотрудник",
  office: "Офис",
  department: "Отдел",
  game_point: "Игровая точка",
  office_visit: "Посещение",
  qr_device: "Устройство офиса",
  manual: "Вручную",
  qr: "По QR-коду",
  credit: "Начисление",
  debit: "Списание",

  admin: "Администратор",
  manager: "Руководитель",
  employee: "Сотрудник",
  shop_item_deleted: "Удаление товара",
  milestone_created: "Создание бонуса",
  milestone_updated: "Изменение бонуса",
  milestone_deleted: "Удаление бонуса",
  task_deleted: "Удаление задания",
  task_linked: "Привязка задания к точкам",
  task_unlinked: "Отвязка задания от точки",
  route_points_set: "Изменение маршрута",
  merch_created: "Создание мерча",
  merch_updated: "Изменение мерча",
  merch_delivery: "Изменение статуса выдачи",
  shop_purchase_refund: "Возврат за покупку",
  nothing_won: "Без выигрыша",
  month: "Месяц",
  day: "День",
  week: "Неделя",
  dynamic_qr: "Динамический QR-код",
  auto_closed: "Закрыто автоматически",
  physical_prize: "Физический приз",
  admin_manual: "Вручную администратором",

  user_created: "Создание сотрудника",
  user_updated: "Изменение данных сотрудника",
  password_reset: "Сброс пароля",
  department_created: "Создание отдела",
  department_updated: "Изменение отдела",
  department_deleted: "Удаление отдела",
  visit_created: "Добавление посещения",
  visit_corrected: "Корректировка посещения",
  office_created: "Создание офиса",
  office_updated: "Изменение офиса",
  device_enrolled: "Регистрация устройства",
  device_revoked: "Отзыв ключа устройства",
  settings_updated: "Изменение правил",
  task_created: "Создание задания",
  task_updated: "Изменение задания",
  shop_item_created: "Создание товара",
  shop_item_updated: "Изменение товара",
  coin_adjustment: "Корректировка баланса",
  admin_adjustment: "Корректировка администратором",
  inventory_granted: "Выдача предмета",
  inventory_revoked: "Отзыв предмета",
  game_point_created: "Создание игровой точки",
  game_point_updated: "Изменение игровой точки",
  settings: "Правила",
  daily_bonus: "Бонус дня",
  shop_purchase: "Покупка в магазине",
  wheel_spin: "Вращение колеса",
  wheel_prize: "Приз колеса",
  milestone: "Бонус за дни участия",

  question: "Вопрос",
  route: "Маршрут",
  other: "Спецзадание",
  blitz: "Блиц",
  draft: "Черновик",
  published: "Включено",
  disabled: "Отключено",
  archived: "Архив",
  pending: "Ожидает",
  delivered: "Выдано",
  cancelled: "Отменено",
  open: "Открыто",
  closed: "Завершено",
  missing_exit: "Нет выхода",
  unknown: "Нет данных",
  present: "Присутствие",
  absent: "Отсутствие",
  remote: "Удалённо",
  vacation: "Отпуск",
  sick_leave: "Больничный",
  completed: "Завершено",
  in_progress: "В процессе",
  assigned: "Назначено",
  expired: "Истекло",
  participation_days: "Дней посещения",
  tasks_completed: "Завершённых заданий",
}
export const options: Record<string, string> = {
  role: "employee manager admin",
  task_type: "question blitz route other",
  lifecycle: "draft published disabled archived",
  delivery_status: "pending delivered cancelled",
  attendance_status: "unknown present absent remote vacation sick_leave",
  metric: "tasks_completed participation_days",
  status: "open closed missing_exit",
}
export const words = (s = "") => s.split(" ").filter(Boolean)
export function sections(admin: boolean) {
  const list: Section[] = []
  function add(group: string, path: string, title: string, columns: string, rest: Partial<Section> = {}) {
    list.push({ group, path, title, columns, ...rest })
  }
  const people = "Команда",
    game = "Игра",
    store = "Награды",
    reports = "Аналитика",
    system = "Система"
  add(people, admin ? "users" : "employees", "Сотрудники", "id last_name first_name email role is_active", {
    paged: true,
    filters: admin ? "q role office_id department_id is_active" : "q",
    fields: admin
      ? "last_name! first_name! patronymic email! role! department_id office_id password"
      : undefined,
  })
  if (admin) {
    add(people, "departments", "Подразделения", "id name manager employees_count description", {
      fields: "name! description manager_id",
      remove: true,
    })
    add(people, "office-visits", "Посещения", "visit_id full_name office check_in_at check_out_at status", {
      period: true,
      filters: "user_id department_id office_id status",
      fields: "user_id! office_id! check_in_at! check_out_at! reason!",
      csv: true,
    })
    add(people, "offices", "Офис", "id name address timezone is_active", {
      fields: "name! address timezone!",
    })
    add(game, "qr-devices", "QR-устройства", "id office_id active last_seen", { remove: true })
    add(game, "game-points", "Игровые точки", "id name office_name floor zone_name is_active", {
      fields: "office_id! name! zone_name floor",
      filters: "office_id zone_name is_active",
    })
    add(game, "tasks", "Игры", "id title task_type lifecycle reward_coins", {
      fields: "title! description task_type! reward_coins!",
      filters: "q task_type is_active",
      remove: true,
    })
    add(store, "shop-items", "Товары", "id name category price is_active", {
      fields: "name! description category price! image_url",
      filters: "category is_active",
      remove: true,
    })
    if (feature("merch")) {
      add(store, "achievements", "Мерч", "id name price required stock is_active", {
        fields: "name! description image_url price! condition stock! required! metric!",
      })
      add(store, "deliveries", "Выдача мерча", "id user_id name delivery_status created_at", {
        period: true,
        filters: "delivery_status",
      })
    }
    add(store, "milestones", "Стрик дней", "id name required_days reward_coins is_active", {
      fields: "name required_days! reward_coins!",
      remove: true,
    })
    add(
      store,
      "fortune-wheel/spins",
      "История выигрышей",
      "spun_at full_name user_id prize_label price_paid delivery_status",
      { period: true, filters: "delivery_status", csv: true },
    )
    add(store, "fortune-wheel/prizes", "Остатки призов", "id label awarded remaining")
  }
  add(
    reports,
    "reports/users-summary",
    "Сводка",
    "user_id full_name department visits_count participation_days tasks_completed",
    { period: true, csv: true, filters: admin ? "user_id department_id" : "" },
  )
  add(
    reports,
    "reports/visits",
    "Отчёт по визитам",
    "full_name office check_in_at check_out_at duration_seconds status",
    { period: true, csv: true, filters: admin ? "user_id office_id department_id" : "user_id" },
  )
  if (admin) add(reports, "reports/activity", "Активность", "date dau", { period: true, csv: true })
  if (feature("analytics"))
    add(
      reports,
      "reports/metrics",
      "Показатели",
      "date dau attendance_percent tasks_completed spins purchases",
      { period: true, filters: admin ? "user_id department_id office_id" : "user_id" },
    )
  if (admin) {
    add(system, "settings", "Настройки", "daily_game_coin_limit")
    add(system, "audit-log", "Журнал действий", "created_at admin_id action target_type target_id", {
      paged: true,
      filters: "admin_id action target_type target_id date_from date_to",
    })
  }
  return list
}
export function fieldName(key: string) {
  return Object.hasOwn(names, key)
    ? names[key]
    : Object.hasOwn(labels, key)
      ? labels[key]
      : key.replaceAll("_", " ")
}
export function display(v: unknown): string {
  if (v == null || v === "") return "—"
  if (typeof v === "boolean") return v ? "Да" : "Нет"
  if (Array.isArray(v)) return v.map(display).join(", ") || "—"
  if (typeof v === "object") {
    const r = v as Row
    return String(
      r.name ??
        r.label ??
        r.title ??
        Object.entries(r)
          .map(([k, val]) => fieldName(k) + " — " + display(val))
          .join(", "),
    )
  }
  if (typeof v === "string" && /^\d{4}-\d\d-\d\dT/.test(v) && Number.isFinite(Date.parse(v)))
    return new Date(v).toLocaleString("ru-RU")
  return Object.hasOwn(labels, String(v)) ? labels[String(v)] : prose(String(v))
}
export const iso = (offset = 0) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  return d.toLocaleDateString("sv-SE")
}
