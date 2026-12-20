import type { Row } from "../src/admin/model"
let stored: Tables | undefined
export function clearTables() {
  stored = undefined
}
type Tables = Record<string, Row[]>
export function tables(defaults: Tables): Tables {
  if (stored) return stored
  const created_at = new Date().toISOString(),
    person = {
      id: 1,
      first_name: "Анна",
      last_name: "Смирнова",
      full_name: "Анна Смирнова",
      role: "employee",
      email: "employee@example.org",
      office_id: 1,
      department_id: 1,
      is_active: true,
    }
  const db: Tables = {
    ...defaults,
    users: [
      person,
      {
        ...person,
        id: 2,
        first_name: "Илья",
        last_name: "Соколов",
        full_name: "Илья Соколов",
        role: "manager",
        email: "team@example.org",
      },
    ],
    departments: [{ id: 1, name: "Аналитика", manager_id: 2 }],
    milestones: [{ id: 1, name: "10 дней", required_days: 10, reward_coins: 5, is_active: true }],
    "qr-devices": [],
    deliveries: [],
    settings: [
      {
        self_registration_enabled: false,
        daily_game_coin_limit: 60,
        rewards: { question: 5 },
        cooldown_days: { question: 2 },
        fortune_wheel: {
          max_spins_per_day: 5,
          prices: [10, 20],
          require_office_presence: true,
          prizes: [{ id: "coin", label: "Коины", weight: 5, type: "coins", value: 10, is_active: true }],
        },
      },
    ],
    "audit-log": [],
    "fortune-wheel/spins": [
      {
        spin_id: 1,
        user_id: 1,
        prize_label: "Термокружка",
        delivery_status: "pending",
        price_paid: 10,
        created_at,
      },
    ],
    "fortune-wheel/prizes": [{ id: "cup", label: "Термокружка", remaining: 4 }],
  }
  persist(db)
  return db
}
export function persist(db: Tables) {
  stored = db
}
export function adminFixture(
  db: Tables,
  role: string,
  path: string,
  method: string,
  body: Row,
  params: URLSearchParams,
  shared: { balance: number; visits: Row[]; items: Row[]; transactions: Row[] },
  save: () => void,
) {
  const fail = (message: string) => Response.json({ error: { message } }, { status: 400 })
  const manager = path.startsWith("/manager/")
  if (manager ? role !== "manager" || method !== "GET" : role !== "admin") return fail("Нет доступа")
  const parts = path.split("/").slice(2)
  let name = parts.shift()!
  if (["fortune-wheel", "reports"].includes(name)) name += "/" + parts.shift()
  if (name === "employees") name = "users"
  const [id, sub, child] = parts
  const table = db[name] ?? (db[name] = [])
  const now = new Date().toISOString()
  const row = table.find((x) => String(x.id ?? x.spin_id) === id)
  const next = (rows: Row[]) => Math.max(0, ...rows.map((x) => Number(x.id) || 0)) + 1
  const list = (rows: Row[]) => {
    const selected = rows.filter((r) =>
      [...params].every(([k, v]) =>
        k === "q"
          ? JSON.stringify(r).toLowerCase().includes(v.toLowerCase())
          : ["date_from", "date_to", "limit", "offset", "format"].includes(k) || String(r[k]) === v,
      ),
    )
    if (params.get("format") === "csv") {
      const cols = Object.keys(rows[0] ?? {})
      return new Response(
        [
          cols.join(";"),
          ...selected.map((r) =>
            cols
              .map(
                (k) =>
                  '"' +
                  String(r[k] ?? "")
                    .replaceAll('"', '""')
                    .replace(/^[=+@-]/, "'") +
                  '"',
              )
              .join(";"),
          ),
        ].join("\n"),
        { headers: { "Content-Type": "text/csv;charset=utf-8" } },
      )
    }
    const offset = Number(params.get("offset")),
      limit = Number(params.get("limit"))
    return Response.json(
      limit ? { items: selected.slice(offset, offset + limit), total: selected.length } : (selected as never),
    )
  }
  const clean = { ...body }
  delete clean.password
  const done = (result: Row = {}) => {
    db["audit-log"].unshift({
      id: next(db["audit-log"]),
      created_at: now,
      admin_id: 3,
      action: method + " " + (sub || name),
      target_type: name,
      target_id: id ?? result.id,
    })
    persist(db)
    save()
    return Response.json(result as never)
  }
  if (method === "GET") {
    if (name === "reports/visits" || name === "office-visits")
      return list(
        db["office-visits"] ??
          shared.visits.map((v) => ({ ...v, visit_id: v.id, user_id: 1, full_name: "Анна Смирнова" })),
      )
    if (name === "reports/users-summary")
      return list(
        db.users.map((u) => ({
          user_id: u.id,
          full_name: u.last_name + " " + u.first_name,
          department_id: u.department_id,
          visits_count: 1,
          participation_days: 1,
          tasks_completed: 0,
        })),
      )
    if (name.startsWith("reports/"))
      return list([
        {
          date: now.slice(0, 10),
          dau: 1,
          attendance_percent: 50,
          tasks_completed: 0,
          spins: 1,
          purchases: 0,
        },
      ])
    if (sub === "statistics")
      return Response.json({ tasks_completed: 0, office_visits: 1, participation_days: 1 })
    if (sub === "attendance") return Response.json({ weeks: [] })
    if (sub === "workdays") return list(db["days" + id] ?? [])
    if (sub === "inventory") return list(id === "1" ? shared.items : (db["items" + id] ?? []))
    if (sub === "wallet")
      return Response.json({
        balance: id === "1" ? shared.balance : (row?.balance ?? 0),
        transactions: {
          items: id === "1" ? shared.transactions : [],
          total: id === "1" ? shared.transactions.length : 0,
        },
      } as never)
    if (sub === "game-activity") return list([])
    if (name === "settings") return Response.json(table[0] as never)
    if (id) return Response.json(row as never)
    return list(table)
  }
  if (name === "offices" && sub === "devices") {
    const device = { id: next(db["qr-devices"]), office_id: Number(id), active: true }
    db["qr-devices"].push(device)
    return done({ ...device, device_key: "test-key-" + device.id })
  }
  if (name === "users" && row && sub) {
    if (sub === "password") return done()
    if (sub === "coin-adjustments") {
      const balance = Number(id === "1" ? shared.balance : (row.balance ?? 0)) + Number(body.amount)
      if (balance < 0) return fail("Недостаточно коинов")
      if (id === "1") {
        shared.balance = balance
        shared.transactions.unshift({
          id: next(shared.transactions),
          created_at: now,
          transaction_type: "adjustment",
          ...clean,
        })
      } else row.balance = balance
      return done()
    }
    if (sub === "inventory") {
      const items = id === "1" ? shared.items : (db["items" + id] ?? (db["items" + id] = []))
      if (method === "DELETE") {
        const i = items.findIndex((v) => String(v.id) === child)
        if (i < 0) return fail("Нет такого предмета")
        items.splice(i, 1)
      } else {
        const item = db["shop-items"].find((x) => x.id === body.shop_item_id)
        if (!item) return fail("Нет товара")
        items.push({ ...item, id: next(items), shop_item_id: item.id, acquired_at: now, is_equipped: false })
      }
      return done()
    }
    const days = db["days" + id] ?? (db["days" + id] = [])
    if (method === "DELETE") {
      const i = days.findIndex((d) => d.work_date === child)
      if (i < 0) return fail("Нет записи")
      days.splice(i, 1)
    } else days.push(...((clean.items as Row[]) ?? [clean]))
    return done()
  }
  if (name === "tasks" && sub && row) {
    if (sub === "versions") {
      const copy = {
        ...row,
        id: next(table),
        lifecycle: "draft",
        is_active: false,
        assignments_count: 0,
        game_points: [],
      }
      table.push(copy)
      return done(copy)
    }
    const ids = (body.game_point_ids ?? []) as number[]
    const points = ids.map((i) => db["game-points"].find((x) => x.id === i))
    if (points.some((x) => !x)) return fail("Проверьте номера точек")
    const current = (row.game_points ?? []) as Row[]
    row.game_points =
      sub === "route-points"
        ? points
        : [...current.filter((p) => String(p.id) !== child && !ids.includes(Number(p.id))), ...points]
    return done()
  }
  if (method === "POST") {
    const item = { ...clean, id: next(table) }
    table.push(item)
    return done(item)
  }
  if (method === "PATCH" && (row || name === "settings")) {
    if (clean.lifecycle) clean.is_active = clean.lifecycle === "published"
    Object.assign(row ?? table[0], clean)
    return done()
  }
  if (method === "DELETE" && row) {
    table.splice(table.indexOf(row), 1)
    return done()
  }
  return fail("Операция недоступна")
}
