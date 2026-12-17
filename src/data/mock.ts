export type PointStatus = "available" | "done" | "closed" | "pending"

export type GamePoint = {
  id: string
  title: string
  place: string
  reward: number
  status: PointStatus
  statusLabel: string
}

export type ActivityStat = {
  id: string
  label: string
  value: string
}

export type Goal = {
  title: string
  price: number
  saved: number
  hint: string
} | null

export type HomeSnapshot = {
  dateLabel: string
  greeting: string
  name: string
  lead: string
  balance: number
  visit: {
    ok: boolean
    title: string
    when: string
    note: string
  }
  pointsTitle: string
  pointsHint: string
  points: GamePoint[]
  goal: Goal
  activity: ActivityStat[]
}

export type Purchase = {
  id: string
  title: string
  received: string
  source: string
  tone: "pink" | "peach" | "lilac" | "mint"
  icon: "shirt" | "coffee" | "star" | "book"
}

export type Cosmetic = {
  id: string
  title: string
  tone: "pink" | "lilac" | "gray" | "peach" | "cream" | "mint"
  icon: "cap" | "glasses" | "headphones" | "palette" | "star" | "shirt"
  owned: boolean
}

export const user = {
  initials: "AC",
  shortName: "Анна Смирнова",
  fullName: "Смирнова Анна Сергеевна",
  role: "Отдел аналитики",
  division: "Департамент данных",
  office: "Офис «Москва-Сити», башня Восток",
  inOffice: true,
  coins: 1240,
  coinsUpdated: "обновлено сейчас",
}

export const profileStats = [
  { label: "Всего заработано", values: ["4 860", "12 480", "28 760"], coin: true },
  { label: "Выполнено заданий", values: ["67", "124", "198"] },
  { label: "Посещение офиса", values: ["3 дня", "14 дней", "46 дней"] },
  { label: "Процент посещения", values: ["60%", "70%", "77%"] },
  { label: "Суммарное время в офисе", values: ["365 часов", "112 часов", "365 часов"] },
  { label: "Использовано колеса фортуны", values: ["15 раз", "10 раз", "15 раз"] },
  { label: "Потрачено на колесо", values: ["150", "300", "450"], coin: true },
]

export const purchases: Purchase[] = [
  {
    id: "hoodie",
    title: "Худи «Альфа-коины»",
    received: "Получено 02.11.2026",
    source: "Покупка",
    tone: "pink",
    icon: "shirt",
  },
  {
    id: "mug",
    title: "Кружка-термос",
    received: "Получено 24.10.2026",
    source: "Покупка",
    tone: "peach",
    icon: "coffee",
  },
  {
    id: "tickets",
    title: "Билет в кино ×2",
    received: "Получено 15.10.2026",
    source: "Колесо фортуны",
    tone: "lilac",
    icon: "star",
  },
  {
    id: "book",
    title: "Книга",
    received: "Получено 01.10.2026",
    source: "Награда за достижение",
    tone: "mint",
    icon: "book",
  },
]

export const cosmetics: Cosmetic[] = [
  { id: "cat", title: "Аватар 1", tone: "pink", icon: "cap", owned: true },
  { id: "second", title: "Аватар 2", tone: "lilac", icon: "glasses", owned: true },
  { id: "frame", title: "Рамка аватара", tone: "gray", icon: "headphones", owned: true },
  { id: "dawn", title: "Фон профиля", tone: "peach", icon: "palette", owned: true },
]

const points: GamePoint[] = [
  {
    id: "coffee",
    title: "Кофе-поинт «Север»",
    place: "3 этаж · у лифтов, рядом с кофемашиной",
    reward: 20,
    status: "available",
    statusLabel: "Доступна",
  },
  {
    id: "library",
    title: "Библиотека",
    place: "5 этаж · переговорная «Книга», стеллаж справа",
    reward: 30,
    status: "available",
    statusLabel: "Доступна",
  },
  {
    id: "lounge",
    title: "Зона отдыха",
    place: "2 этаж · за ресепшеном, у дивана",
    reward: 15,
    status: "done",
    statusLabel: "Выполнено сегодня",
  },
  {
    id: "gym",
    title: "Спортзал",
    place: "−1 этаж · вход с лестницы Б",
    reward: 25,
    status: "closed",
    statusLabel: "Откроется в 18:00",
  },
]

export const homeInOffice: HomeSnapshot = {
  dateLabel: "Понедельник, 9 ноября",
  greeting: "С возвращением,",
  name: "Анна!",
  lead: "Выполняйте игровые задания на точках офиса и получайте Альфа-коины. Обменивайте их на награды в магазине.",
  balance: 1240,
  visit: {
    ok: true,
    title: "Посещение зарегистрировано",
    when: "9 ноября · отмечено в 09:12",
    note: "Игровые точки и колесо фортуны доступны, пока вы в офисе.",
  },
  pointsTitle: "Игровые точки · 4 в офисе",
  pointsHint: "Выберите точку и отсканируйте QR-код на месте",
  points,
  goal: {
    title: "Беспроводные наушники",
    price: 2000,
    saved: 1240,
    hint: "Осталось 760 коинов — это ≈ 31 задание или ~8 дней активности",
  },
  activity: [
    { id: "tasks", label: "Заданий сегодня", value: "3" },
    { id: "earned", label: "Заработано сегодня", value: "+65" },
    { id: "days", label: "Посещаемость за неделю", value: "60%" },
  ],
}

export const homeAway: HomeSnapshot = {
  dateLabel: "Понедельник, 9 ноября",
  greeting: "С возвращением,",
  name: "Анна!",
  lead: "Выполняйте игровые задания на точках офиса и получайте Альфа-коины. Обменивайте их на награды в магазине.",
  balance: 1240,
  visit: {
    ok: false,
    title: "Посещение не зарегистрировано",
    when: "9 ноября",
    note: "Чтобы отметиться, отсканируйте QR-код на ресепшене или приложите пропуск к турникету.",
  },
  pointsTitle: "Игровые точки · 4 в офисе",
  pointsHint: "Выберите точку и отсканируйте QR-код на месте",
  points: points.map((point) => ({
    ...point,
    status: "pending" as const,
    statusLabel: "Отметьте посещение",
  })),
  goal: null,
  activity: [
    { id: "tasks", label: "Заданий сегодня", value: "0" },
    { id: "earned", label: "Заработано сегодня", value: "+0" },
    { id: "days", label: "Посещаемость за неделю", value: "20%" },
  ],
}

export type OfficeStatus = "in" | "away" | "left"

export const homeLeft: HomeSnapshot = {
  dateLabel: "Понедельник, 9 ноября",
  greeting: "С возвращением,",
  name: "Анна!",
  lead: "Выполняйте игровые задания на точках офиса и получайте Альфа-коины. Обменивайте их на награды в магазине.",
  balance: 1240,
  visit: {
    ok: false,
    title: "Выход зарегистрирован",
    when: "9 ноября · выход в 18:04",
    note: "Игровые точки и колесо фортуны снова откроются, когда отметите следующее посещение.",
  },
  pointsTitle: "Игровые точки · недоступны вне офиса",
  pointsHint: "Сканирование QR-кодов выключено до следующего визита",
  points: points.map((point) => ({
    ...point,
    status: "closed" as const,
    statusLabel: "Вне офиса",
  })),
  goal: null,
  activity: [
    { id: "tasks", label: "Заданий сегодня", value: "3" },
    { id: "earned", label: "Заработано сегодня", value: "+65" },
    { id: "days", label: "Посещаемость за неделю", value: "60%" },
  ],
}

export type ShopIcon = "shirt" | "star" | "palette" | "headphones" | "coffee" | "cap"

export type CatalogProduct = {
  id: string
  title: string
  description: string
  price: number
  category: "avatar" | "background" | "badge" | "merch"
  image: string
}

export const catalog: CatalogProduct[] = [
  {
    id: "frame-pulse",
    title: "Рамка профиля «Пульс»",
    description: "Градиентовая рамка с красным свечением",
    price: 2000,
    category: "avatar",
    image: "/shop/pulse.png",
  },
  {
    id: "avatar-fox",
    title: "Аватар «Альфа-лис»",
    description: "Лис в красном худи для аватара",
    price: 900,
    category: "avatar",
    image: "/shop/fox.png",
  },
  {
    id: "bg-dawn",
    title: "Фон профиля «Рассвет»",
    description: "Тёплый градиент для профиля",
    price: 450,
    category: "background",
    image: "/shop/sunrise.png",
  },
  {
    id: "bg-mint",
    title: "Фон профиля «Мята»",
    description: "Мятный фон с мягкими волнами",
    price: 1500,
    category: "background",
    image: "/shop/mint.png",
  },
  {
    id: "theme-neon",
    title: "Тема профиля «Неон»",
    description: "Контрастная тема с неоновыми линиями",
    price: 1800,
    category: "background",
    image: "/shop/neon.png",
  },
  {
    id: "badge-premiere",
    title: "Значок профиля «Премьера»",
    description: "Золотой значок рядом с именем",
    price: 700,
    category: "badge",
    image: "/shop/star.png",
  },
  {
    id: "stickers",
    title: "Стикерпак «Альфа-эмоции»",
    description: "Восемь реакций для профиля",
    price: 1100,
    category: "merch",
    image: "/shop/stickers.png",
  },
  {
    id: "theme-orbit",
    title: "Тема профиля «Орбита»",
    description: "Анимированный космический фон",
    price: 5000,
    category: "background",
    image: "/shop/orbit.png",
  },
]

export type AchievementOffer = {
  id: string
  title: string
  description: string
  price: number
  progress: number
  total: number
  condition: string
  icon: ShopIcon
  tone: "shirt" | "mug" | "dinner" | "badge" | "parking"
}

export const achievementOffers: AchievementOffer[] = [
  {
    id: "tee",
    title: "Футболка «Первооткрыватель»",
    description: "Эксклюзивный мерч для активных участников",
    price: 600,
    progress: 50,
    total: 50,
    condition: "Выполнить 50 игровых заданий",
    icon: "shirt",
    tone: "shirt",
  },
  {
    id: "mug-name",
    title: "Именная кружка",
    description: "Кружка с вашим именем",
    price: 500,
    progress: 20,
    total: 20,
    condition: "Посетить офис 20 раз",
    icon: "coffee",
    tone: "mug",
  },
  {
    id: "dinner",
    title: "Ужин с командой",
    description: "Сертификат в ресторан на 4 персоны",
    price: 3000,
    progress: 30,
    total: 30,
    condition: "30 дней игровой активности",
    icon: "star",
    tone: "dinner",
  },
  {
    id: "gold-badge",
    title: "Золотой значок",
    description: "Значок на профиль и рамка аватара",
    price: 1000,
    progress: 198,
    total: 300,
    condition: "Выполнить 300 игровых заданий",
    icon: "star",
    tone: "badge",
  },
  {
    id: "parking",
    title: "Парковочное место",
    description: "Персональное место на день",
    price: 2500,
    progress: 37,
    total: 60,
    condition: "Посетить офис 60 раз",
    icon: "cap",
    tone: "parking",
  },
]

export type Leader = {
  id: string
  name: string
  initials: string
  role: string
  percent: number
  coins: number
  tasks: number
  tone: string
}

const weekLeaders: Leader[] = [
  { id: "1", name: "Дмитрий Орлов", initials: "ДО", role: "Разработка", percent: 100, coins: 1340, tasks: 96, tone: "blue" },
  { id: "2", name: "Мария Ким", initials: "МК", role: "Маркетинг", percent: 96, coins: 1180, tasks: 88, tone: "violet" },
  { id: "3", name: "Игорь Белов", initials: "ИБ", role: "Продажи", percent: 92, coins: 1420, tasks: 102, tone: "orange" },
  { id: "4", name: "Елена Волкова", initials: "ЕВ", role: "HR", percent: 90, coins: 990, tasks: 71, tone: "green" },
  { id: "5", name: "Сергей Лебедев", initials: "СЛ", role: "Разработка", percent: 88, coins: 1050, tasks: 77, tone: "blue" },
  { id: "6", name: "Ольга Новикова", initials: "ОН", role: "Финансы", percent: 86, coins: 870, tasks: 63, tone: "violet" },
  { id: "7", name: "Анна Смирнова", initials: "АС", role: "Отдел аналитики", percent: 84, coins: 920, tasks: 68, tone: "red" },
  { id: "8", name: "Павел Зайцев", initials: "ПЗ", role: "Юристы", percent: 82, coins: 760, tasks: 55, tone: "pink" },
  { id: "9", name: "Наталья Фролова", initials: "НФ", role: "Аналитика", percent: 80, coins: 810, tasks: 58, tone: "orange" },
  { id: "10", name: "Артём Соколов", initials: "АС", role: "Продажи", percent: 76, coins: 640, tasks: 47, tone: "gray" },
]

function shiftLeaders(coinDelta: number, taskDelta: number): Leader[] {
  return weekLeaders.map((leader) => ({
    ...leader,
    coins: leader.coins + coinDelta,
    tasks: leader.tasks + taskDelta,
  }))
}

export const leaderboardPeriods = [
  { id: "week", label: "Неделя", total: 128, leaders: weekLeaders },
  { id: "month", label: "Месяц", total: 136, leaders: shiftLeaders(240, 18) },
  { id: "years", label: "Последние 3 года", total: 154, leaders: shiftLeaders(1800, 120) },
]

export type WheelPrize = {
  id: string
  label: string
  short: string
  chance: number
  coins: number
  start: number
  span: number
  kind?: "retry"
}

export const wheelPrizes: WheelPrize[] = [
  { id: "c10", label: "10 Альфа-коинов", short: "10", chance: 32, coins: 10, start: 1, span: 116 },
  { id: "c25", label: "25 Альфа-коинов", short: "25", chance: 25, coins: 25, start: 117, span: 86 },
  { id: "c50", label: "50 Альфа-коинов", short: "50", chance: 18, coins: 50, start: 203, span: 61 },
  { id: "c100", label: "100 Альфа-коинов", short: "100", chance: 12, coins: 100, start: 264, span: 36 },
  { id: "c200", label: "200 Альфа-коинов", short: "200", chance: 8, coins: 200, start: 300, span: 25 },
  { id: "again", label: "Повтор", short: "Повтор", chance: 4, coins: 0, start: 325, span: 20, kind: "retry" },
  { id: "small", label: "Мелкий приз", short: "Мелкий приз", chance: 1, coins: 5, start: 345, span: 15 },
]

export const wheelHistory = [
  { id: "h1", who: "Анна", when: "сегодня, 09:40", prize: "+50" },
  { id: "h2", who: "Игорь", when: "07.11, 12:15", prize: "Мелкий приз" },
  { id: "h3", who: "Ольга", when: "06.11, 16:02", prize: "Повтор" },
]

export const wheelCost = 40
export const wheelAttemptsTotal = 5

export type QuizQuestion = {
  id: string
  prompt: string
  answers: string[]
  correct: number
  reward: number
}

export const regularQuestion: QuizQuestion = {
  id: "q1",
  prompt: "В каком году основан Альфа-Банк?",
  answers: ["1990", "1991", "1994", "2001"],
  correct: 0,
  reward: 20,
}

export const blitzQuestions: QuizQuestion[] = [
  {
    id: "b1",
    prompt: "Сколько Альфа-коинов даёт кофе-поинт «Север»?",
    answers: ["10", "20", "30", "50"],
    correct: 1,
    reward: 15,
  },
  {
    id: "b2",
    prompt: "Где находится библиотека офиса?",
    answers: ["2 этаж", "5 этаж", "−1 этаж", "Ресепшен"],
    correct: 1,
    reward: 15,
  },
  {
    id: "b3",
    prompt: "Сколько попыток колеса доступно в день?",
    answers: ["1", "3", "5", "10"],
    correct: 2,
    reward: 15,
  },
]

export const specialQuestion: QuizQuestion = {
  id: "s1",
  prompt: "Какая награда открывается после 50 выполненных заданий?",
  answers: ["Парковка", "Футболка «Первооткрыватель»", "Золотой значок", "Ужин с командой"],
  correct: 1,
  reward: 40,
}

export const routeStops = [
  { id: "coffee", title: "Кофе-поинт «Север»", place: "3 этаж", reward: 20 },
  { id: "library", title: "Библиотека", place: "5 этаж", reward: 30 },
  { id: "lounge", title: "Зона отдыха", place: "2 этаж", reward: 15 },
]

export function formatCoins(value: number) {
  return new Intl.NumberFormat("ru-RU").format(value)
}
