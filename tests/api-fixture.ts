import { tables, adminFixture, persist, clearTables } from "./admin-fixture.ts"
import type { S } from "../src/api/client"
const now = () => new Date().toISOString()
const points = ["Кофе-поинт «Север»", "Библиотека", "Зона отдыха", "Переговорная"].map((name, i) => ({
  name,
  id: i + 1,
  office_id: 1,
  location: ["3 этаж · у кофемашины", "5 этаж · у стеллажа", "2 этаж · у дивана", "2 этаж · зал «Урал»"][i],
}))
const catalog = ["fox", "mint", "pulse", "neon", "orbit", "star", "stickers", "sunrise"].map((image, i) => ({
  id: i + 1,
  name: ["Альфа-лис", "Мята", "Пульс", "Неон", "Орбита", "Премьера", "Эмоции", "Рассвет"][i],
  price: [200, 380, 500, 700, 1400, 950, 360, 450][i],
  category: i === 0 ? "Аватар" : i === 5 ? "profile_badge" : "Фон",
  image_url: "/shop/" + image + ".png",
  is_active: true,
}))
const merch = [
  {
    id: 101,
    name: "Термокружка",
    description: "Стальная кружка с крышкой",
    price: 600,
    required: 1,
    stock: 4,
  },
  {
    id: 102,
    name: "Рюкзак",
    description: "Рюкзак с отделением для ноутбука",
    price: 1500,
    required: 3,
    stock: 2,
  },
  { id: 103, name: "Блокнот", description: "Блокнот А5", price: 200, required: 1, stock: 0 },
].map((i) => ({
  ...i,
  revision: 0,
  metric: "tasks_completed",
  category: "Мерч",
  image_url: "/shop/reward-" + i.id + ".svg",
  is_active: true,
}))
const office = { id: 1, name: "Тестовый офис", timezone: "Asia/Yekaterinburg", address: null }
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: office.timezone })
function initial() {
  return {
    role: "employee",
    goal: null as { kind: string; id: number } | null,
    photo: null as string | null,
    avatar: null as S["Avatar"] | null,
    balance: 1240,
    day: today(),
    awards: {} as Record<number, number>,
    cycle: 0,
    visits: [
      {
        id: 1,
        office,
        check_in_at: now(),
        check_out_at: null,
        duration_seconds: null,
        status: "open",
        detection_method: "qr",
      },
    ] as S["OfficeVisitResponse"][],
    assignments: [] as S["AssignmentView"][],
    items: [] as S["InventoryItemResponse"][],
    transactions: [] as {
      id: number
      amount: number
      reason: string
      created_at: string
      transaction_type: string
    }[],
    spins: 0,
    receipts: {} as Record<string, object>,
    prefs: { enabled: false, start: "09:00", end: "18:00" },
    read: false,
  }
}
function task(id: number): S["AssignmentView"] {
  const quiz = [
    ["Что можно сделать с Альфа-коинами?", "Купить награду", "Перевести на карту", "Обменять на рубли"],
    ["Где найти список своих призов?", "В профиле", "В сканере", "В таблице лидеров"],
    ["Как отметить выход из офиса?", "Сканировать офисный QR", "Выйти из аккаунта", "Закрыть браузер"],
    ["Сколько этапов в этом маршруте?", "Три", "Пять", "Восемь"],
    ["Что отмечает общий QR-код офиса?", "Вход и выход", "Покупку", "Смену аватара"],
  ]
  const type = ["question", "blitz", "route", "other"][id - 1]
  const questions = (id === 3 ? [] : id === 2 ? quiz.slice(1, 4) : [quiz[id === 1 ? 0 : 4]]).map(
    ([text, ...answers], i) => {
      const options = answers.map((text, j) => ({ text, id: j + 1 }))
      options.push(...options.splice(0, (i + 1) % 3))
      return { id: i + 1, text, options, question_type: "single", selected_option_id: null }
    },
  )
  return {
    id,
    status: "assigned",
    assigned_at: now(),
    expires_at: null,
    game_point: points[id - 1],
    questions,
    result: null,
    task: {
      id,
      title: ["Кофейная пауза", "Блиц об игре", "Прогулка по офису", "Особый вопрос"][id - 1],
      description: [
        "Выберите один вариант ответа.",
        "Три вопроса подряд. За все верные ответы полагается бонус.",
        "Найдите объект на экране и пройдите ещё две точки.",
        "Один вопрос с повышенной наградой.",
      ][id - 1],
      type,
      presentation: {
        object_id: ["coffee", "book", "marker", "coin"][id - 1],
        effect: id === 2 ? "confetti" : "sparkles",
        stages: [
          {},
          { hint: "Ищите стеллаж на пятом этаже.", instruction: "Сканируйте код 2." },
          { hint: "Ищите кофемашину на третьем этаже.", instruction: "Сканируйте код 1." },
        ],
      },
    },
    route:
      id === 3
        ? {
            completed_steps: 1,
            total_steps: 3,
            next_point: points[1],
            points: [points[2], points[1], points[0]].map((p, i) => ({ ...p, completed: i === 0 })),
          }
        : null,
  }
}
let db = initial()
export const state = () => db
export function reset() {
  clearTables()
  db = initial()
}
export function handler(
  path: string,
  method: string,
  body: Record<string, string | number>,
  op: string,
  params: URLSearchParams,
) {
  if (!db.day) Object.assign(db, initial())
  if (db.day !== today()) {
    db.day = today()
    db.awards = {}
    db.assignments = []
    db.spins = 0
    if (db.visits[0].status === "open") db.visits[0].status = "missing_exit"
  }
  const send = (data: unknown) => {
    return Response.json(data as Parameters<typeof Response.json>[0])
  }
  const error = (message: string) => Response.json({ error: { message } }, { status: 400 })
  const record = (amount: number, reason: string) => {
    db.balance += amount
    db.transactions.unshift({
      id: db.transactions.length + 1,
      amount,
      reason,
      created_at: now(),
      transaction_type: amount < 0 ? "spend" : "earn",
    })
  }
  const page = (rows: unknown[]) => {
    const offset = Number(params.get("offset"))
    return send({ total: rows.length, items: rows.slice(offset, offset + Number(params.get("limit") || 20)) })
  }
  const visit = db.visits[0],
    open = visit.status === "open"
  const id = Number(path.split("/")[3])
  const done = db.assignments.filter((a) => a.status === "completed")
  const earned = Object.values(db.awards).reduce((a, b) => a + b, 0)
  function award(a: S["AssignmentView"], value: number, extra = 0) {
    const coins_awarded = Math.min(value, 60 - earned),
      bonus_awarded = Math.min(extra, 60 - earned - coins_awarded)
    const total = coins_awarded + bonus_awarded
    db.awards[a.id] = (db.awards[a.id] || 0) + total
    if (total) record(total, a.task.title)
    return { coins_awarded, bonus_awarded, daily_limit_reached: earned + total >= 60 }
  }
  if (path === "/auth/login") db.role = String(body.role || "employee")
  if (path.startsWith("/auth/"))
    return send({
      access_token: "local-fixture",
      token_type: "bearer",
      expires_in: 3600,
      must_change_password: false,
      needs_avatar: !db.avatar,
    })
  const state = tables({
    offices: [{ ...office, is_active: true }],
    "game-points": points.map((p) => ({ ...p, is_active: true, office_name: office.name })),
    tasks: points.map((p) => ({
      ...task(p.id).task,
      task_type: task(p.id).task.type,
      assignments_count: p.id === 1 ? 1 : 0,
      lifecycle: "published",
      reward_coins: p.id === 4 ? 30 : 10,
      is_active: true,
      questions: task(p.id).questions?.map((q) => ({
        ...q,
        options: q.options.map((o) => ({ ...o, is_correct: o.id === 1 })),
      })),
    })),
    "shop-items": catalog,
    achievements: merch,
  })
  if (path.startsWith("/admin/") || path.startsWith("/manager/")) {
    if (!state["office-visits"])
      state["office-visits"] = db.visits.map((v) => ({
        ...v,
        user_id: 1,
        visit_id: v.id,
        full_name: "Анна Смирнова",
      }))
    return adminFixture(state, db.role, path, method, body, params, db, () => {})
  }
  if (path === "/leaderboard")
    return send({
      items: [
        {
          rank: 1,
          name: "А. Смирнова",
          attendance_percent: params.get("period") === "week" ? 50 : 30,
          coins_earned: earned,
          tasks_completed: done.length,
          is_me: true,
        },
        ...[1,3,4].map(rank => ({rank,name:"И. Иванов",attendance_percent:rank===1 ? (params.get("period")==="week"?50:30):0,coins_earned:0,tasks_completed:0,is_me:false})),
      ],
    })
  if (path === "/me/goal") {
    if (method === "PUT") db.goal = { id: Number(body.id), kind: String(body.kind) }
    if (method === "DELETE") db.goal = null
    return send(db.goal)
  }
  if (path === "/me/photo" && method === "DELETE") {
    db.photo = null
    return send({})
  }
  if (path === "/me/photo" && method === "PUT") {
    db.photo = String(body.photo || "") || null
    return send({})
  }
  if (path === "/me")
    return send({
      id: 1,
      first_name: "Анна",
      last_name: "Смирнова",
      full_name: "Анна Смирнова",
      email: "employee@example.org",
      department: { name: "Аналитика" },
      role: db.role ?? "employee",
      office_name: office.name,
      office_id: 1,
      equipped_items: db.items.filter((i) => i.is_equipped).map((i) => ({ ...i, slot: i.category })),
      wallet: { balance: db.balance },
      avatar_url: db.photo,
      ar_avatar:
        db.avatar ?? (db.role && db.role !== "employee" ? { character: "female", face: 1, outfit: 1 } : null),
    })
  if (path === "/me/ar-avatar") {
    db.avatar = { ...db.avatar, ...body } as S["Avatar"]
    return send(db.avatar)
  }
  if (path === "/me/office-visits") return page(db.visits)
  if (path === "/visits/scan") {
    if (open) {
      visit.status = "closed"
      visit.check_out_at = now()
      visit.duration_seconds = Math.floor((Date.now() - Date.parse(visit.check_in_at)) / 1000)
    } else db.visits.unshift({ ...initial().visits[0], id: visit.id + 1 })
    return send({ event: open ? "exit" : "entry", occurred_at: now(), visit: db.visits[0] })
  }
  if (path === "/me/notifications") return send(db.read ? [] : [{ id: 1, kind: "exit", created_at: now() }])
  if (path.endsWith("/read")) {
    db.read = true
    return send({})
  }
  if (path === "/me/reminders") {
    if (method === "PUT") Object.assign(db.prefs, body)
    return send(db.prefs)
  }
  if (path === "/me/attendance") return send({ weeks: [], absences: [] })
  if (path === "/me/statistics")
    return send({
      attendance_percent: params.get("period") === "month" ? 25 : params.get("period") === "week" ? 50 : 30,
      coins_earned_total: db.transactions.reduce((n, t) => n + Math.max(t.amount, 0), 0),
      coins_spent_total: db.transactions.reduce((n, t) => n - Math.min(t.amount, 0), 0),
      items_purchased: db.items.length,
      paid_purchases: db.items.filter((i) => i.description !== "Приз колеса фортуны").length,
      missed_weeks: 0,
      tasks_completed: done.length,
      office_visits: db.visits.length,
      participation_days: 1,
      office_time_seconds: 0,
      fortune_wheel_spins: db.spins,
      fortune_wheel_coins_spent: db.transactions
        .filter((t) => t.reason === "Попытка")
        .reduce((n, t) => n - t.amount, 0),
      fortune_wheel_coins_won: db.transactions
        .filter((t) => t.reason === "Выигрыш")
        .reduce((n, t) => n + t.amount, 0),
      penalty_coins: 0,
      refunded_coins: 0,
    })
  if (path === "/me/coin-transactions") return page(db.transactions)
  if (path === "/me/game-activity")
    return page(
      db.assignments.map((a) => ({
        assignment_id: a.id,
        task_title: a.task.title,
        status: a.status,
        assigned_at: a.assigned_at,
        coins_awarded: db.awards[a.id] ?? 0,
      })),
    )
  if (path === "/game/today")
    return send({
      date: today(),
      attendance_percent: 50,
      assignments: db.assignments,
      game_coins_earned_today: earned,
      daily_limit_remaining: 60 - earned,
    })
  if (path === "/game-points")
    return send(
      points.map((p) => {
        const a = db.assignments.find((item) => item.id === p.id)
        return {
          ...p,
          status: a?.status || "available",
          available: a?.status !== "completed",
          assignment_id: a?.id,
        }
      }),
    )
  if (path === "/game-points/scan") {
    if (!open) return error("Отметьте вход в офис.")
    const pid = Number(String(body.qr_code).split("-")[1])
    if (!points.some((p) => p.id === pid)) return error("Неизвестный тестовый код")
    const old = db.assignments.find((a) => a.id === pid),
      a = old || task(pid)
    if (!old) {
      db.assignments.push(a)
      if (a.route) return send({ assignment: a, route_step: { accepted: true, ...award(a, 10) } })
    }
    return send({ assignment: a, status: old ? "existing" : "assigned" })
  }
  if (path.startsWith("/game/assignments/")) {
    const a = db.assignments.find((a) => a.id === id)
    if (!a) return error("Сначала отсканируйте точку")
    if (method === "GET") return send(a)
    if (!open) return error("Отметьте вход в офис.")
    const questions = a.questions!,
      q = questions.find((q) => q.id === body.question_id)
    if (!q || q.selected_option_id != null) return error("Ответ уже принят")
    if (body.option_id !== 1 && !("attempts_remaining" in q)) {
      Object.assign(q,{attempts_remaining:1})
      a.status = "in_progress"
      return send({assignment:a, is_correct:false, attempts_remaining:1,coins_awarded:0,bonus_awarded:0})
    }
    q.selected_option_id = Number(body.option_id)
    q.is_correct = body.option_id === 1
    q.correct_option_id = 1
    const completed = questions.every((q) => q.selected_option_id != null)
    const score = questions.filter((q) => q.is_correct).length,
      price = id === 2 ? 5 : id === 4 ? 30 : 10
    const grant = award(a, q.is_correct ? price : 0, completed && score === 3 ? 5 : 0)
    a.status = completed ? "completed" : "in_progress"
    if (completed)
      a.result = {
        score,
        coins_awarded: db.awards[id] - grant.bonus_awarded,
        bonus_awarded: grant.bonus_awarded,
        status: score ? "completed" : "failed",
        completed_at: now(),
      }
    return send({
      assignment: a,
      completed,
      is_correct: q.is_correct,
      correct_option_id: 1,
      ...grant,
    })
  }
  if (path.startsWith("/game-routes/")) {
    const a = db.assignments.find((a) => a.id === Number(path.split("/")[2])),
      r = a?.route
    if (!open) return error("Отметьте вход в офис.")
    if (!a || !r || !r.next_point || body.qr_code !== "point-" + r.next_point.id)
      return Response.json({error:{code:"INVALID_ROUTE_STEP",message:"Нужна другая точка маршрута."}},{status:409})
    r.points[r.completed_steps].completed = true
    r.completed_steps++
    r.next_point = r.completed_steps === 2 ? points[0] : null
    a.status = r.next_point ? "in_progress" : "completed"
    const grant = award(a, 10, r.next_point ? 0 : 15)
    if (!r.next_point)
      a.result = {
        status: "completed",
        score: 3,
        coins_awarded: db.awards[a.id] - grant.bonus_awarded,
        bonus_awarded: grant.bonus_awarded,
        completed_at: now(),
      }
    return send({ assignment: a, route_step: { accepted: true, ...grant } })
  }
  const goods = state["shop-items"] as typeof catalog
  const rewards = (state.achievements as typeof merch).map((i) => ({
    ...i,
    progress: done.length,
    can_purchase: i.stock > 0 && done.length >= i.required && db.balance >= i.price,
    is_owned: db.items.some((x) => x.shop_item_id === i.id),
  }))
  if (path === "/shop/achievements") return send(rewards.filter((i) => i.is_active))
  if (path === "/shop/items")
    return send(
      goods.map((i) => ({
        ...i,
        is_owned: db.items.some((x) => x.shop_item_id === i.id),
        can_purchase: db.balance >= i.price,
      })),
    )
  if (path === "/me/inventory") return send(db.items)
  if (path.startsWith("/me/inventory/")) {
    const item = db.items.find((i) => i.id === id)
    if (!item) return error("Предмет не найден")
    for (const i of db.items)
      if (i.category === item.category) i.is_equipped = i === item && Boolean(body.is_equipped)
    return send(item)
  }
  if (op && db.receipts[op]) return send(db.receipts[op])
  if (path === "/shop/purchases") {
    const i = [...goods, ...rewards].find((i) => i.id === body.shop_item_id)
    if (
      !i ||
      !i.is_active ||
      ("can_purchase" in i && !i.can_purchase) ||
      db.balance < i.price ||
      db.items.some((x) => x.shop_item_id === i.id)
    )
      return error("Покупка недоступна")
    db.items.push({ ...i, shop_item_id: i.id, is_equipped: false, acquired_at: now(), description: null })
    if ("stock" in i) {
      const source = state.achievements.find((x) => x.id === i.id)!
      source.stock = Number(i.stock) - 1
      state.deliveries.push({
        id: state.deliveries.length + 1,
        user_id: 1,
        name: i.name,
        delivery_status: "pending",
        created_at: now(),
      })
      persist(state)
    }
    record(-i.price, i.name)
    return send((db.receipts[op] = { balance: db.balance }))
  }
  const price = db.spins < 5 ? 10 + 5 * db.cycle * (db.cycle + 1) : null
  const prizes = [10, 25, 50, 100, 200, 5, 15, 250].map((value, i) => ({
    id: String(i),
    type: i === 7 ? "physical" : i === 5 ? "shop_item" : "coins",
    label: i === 7 ? "Термокружка" : i === 5 ? "Цифровой предмет" : value + " коинов",
    shop_item_id: i === 5 ? 6 : null,
    value,
    section: i + 1,
    weight: [32, 24, 17, 10, 7, 5, 4, 1][i],
  }))
  const can = open && price != null && price <= db.balance
  const reset = new Date(Date.parse(today() + "T00:00:00+05:00") + 86400000).toISOString()
  if (path === "/fortune-wheel/state")
    return send({
      prizes,
      balance: db.balance,
      in_office: open,
      can_spin: can,
      requires_office_presence: true,
      next_spin_price: price,
      spins_left_today: 5 - db.spins,
      max_spins_per_day: 5,
      resets_at: reset,
      price_resets_at: null,
    })
  if (path === "/fortune-wheel/spins" && can && price !== null) {
    db.cycle++
    let prize = prizes[[2, 5, 0, 3, 7][db.spins++]]
    if (prize.type === "shop_item" && db.items.some((i) => i.shop_item_id === 6)) prize = prizes[1]
    record(-price, "Попытка")
    if (prize.type === "coins") record(prize.value, "Выигрыш")
    if (prize.type === "shop_item" && !db.items.some((i) => i.shop_item_id === 6)) {
      db.items.push({
        ...catalog[5],
        shop_item_id: 6,
        is_equipped: false,
        acquired_at: now(),
        description: "Приз колеса фортуны",
      })
    }
    if (prize.type === "physical") db.cycle = 0
    return send(
      (db.receipts[op] = {
        prize,
        price_paid: price,
        balance: db.balance,
        delivery_status: prize.type === "physical" ? "pending" : null,
      }),
    )
  }
  return error("Операция недоступна в деморежиме")
}
