import { RemoveRecord } from "./RemoveRecord"
import { backdropClick } from "../components/backdrop"
import { GameForm } from "./GameForm"
import { InlineSettings } from "./Settings"
import { records } from "./data"
import { Calendar, Charts } from "./Views"
import { useEffect, useRef, useState } from "react"
import { Link, NavLink, useParams, Navigate } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { api, adminChanged, cache, ApiError, feature, useMe, useData } from "../api/client"
import { Loading } from "../components/Layout"
import { Editor, Field, type Action } from "./Editor"
import { sections, display, fieldName, words, iso, type Row, type Section } from "./model"
import { Devices } from "./Devices"
import { Card } from "./Card"
import "./console.css"

function Data({ value }: { value: unknown }) {
  if (Array.isArray(value))
    return value.length ? (
      <div>
        {value.map((v, i) => (
          <div className="subrow" key={i}>
            <Data value={v} />
          </div>
        ))}
      </div>
    ) : (
      <>Нет записей</>
    )
  if (!value || typeof value !== "object") return <>{display(value)}</>
  return (
    <dl>
      {Object.entries(value)
        .filter(([k]) => !/(password|secret|device_key|token|qr_code)/i.test(k))
        .map(([k, v]) => (
          <div key={k}>
            <dt>{fieldName(k)}</dt>
            <dd>
              <Data value={v} />
            </dd>
          </div>
        ))}
    </dl>
  )
}
function Detail({ path }: { path: string }) {
  const [offset, set] = useState(0)
  const paged = /\/(wallet|game-activity)$/.test(path)
  const q = useData<Row>(path + (paged ? "?limit=20&offset=" + offset : ""))
  const total = Number((q.data?.transactions as Row)?.total ?? q.data?.total ?? 0)
  return (
    <>
      <Loading query={q} />
      {q.data && <Data value={q.data} />}
      {paged && <Pager offset={offset} total={total} set={set} />}
    </>
  )
}
function Pager({ offset, total, set }: { offset: number; total: number; set: (n: number) => void }) {
  if (!offset && total <= 20) return null
  return (
    <footer>
      <button className="btn" disabled={!offset} onClick={() => set(offset - 20)}>
        Назад
      </button>
      <span>
        {offset + 1} — {Math.min(offset + 20, total)} из {total}
      </span>
      <button className="btn" disabled={offset + 20 >= total} onClick={() => set(offset + 20)}>
        Далее
      </button>
    </footer>
  )
}
function Download({ path, text, file, point }: { path: string; text: string; file: string; point?: string }) {
  const [error, warn] = useState(""),
    [busy, set] = useState(false)
  const [preview, show] = useState("")
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!preview) return
    dialog.current?.showModal()
    return () => URL.revokeObjectURL(preview)
  }, [preview])
  async function save(open = false) {
    set(true)
    warn("")
    try {
      const format = file.endsWith(".csv") ? "csv" : "png"
      const blob = await api<Blob>(
        path + (path.includes("?") ? "&" : "?") + "format=" + format,
        "GET",
        undefined,
        {},
        undefined,
        format === "csv" ? "text/csv" : "image/png",
      )
      if (open) {
        show(URL.createObjectURL(blob))
        return
      }
      const a = document.createElement("a")
      a.download = file
      a.href = URL.createObjectURL(blob)
      a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 30000)
    } catch (e) {
      warn((e as Error).message)
    } finally {
      set(false)
    }
  }
  return (
    <>
      {point && (
        <button className="btn btn-red" onClick={() => void save(true)} disabled={busy}>
          Открыть QR
        </button>
      )}
      {preview && (
        <dialog
          onClick={backdropClick()}
          ref={dialog}
          className="panel-dialog point-preview"
          aria-label="QR игровой точки"
          onClose={() => show("")}
        >
          <header className="controls">
            <h2>{point}</h2>
            <button
              type="button"
              className="round-close"
              aria-label="Закрыть"
              onClick={() => dialog.current?.close()}
            >
              ×
            </button>
          </header>
          <img alt="QR игровой точки" src={preview} />
          <a className="btn" href={preview} download={file}>
            Скачать PNG
          </a>
        </dialog>
      )}
      <button className="btn" onClick={() => void save()} disabled={busy}>
        {text}
      </button>
      {error && <p role="alert">{error}</p>}
    </>
  )
}
type Props = { section: Section; admin: boolean }
function Actions({
  done,
  close,
  section: s,
  admin,
  r,
  path,
  edit,
}: { done: (message: string) => void; close: () => void; r: Row; path: string; edit: (a: Action) => void } & Props) {
  const [tab, open] = useState(s.path === "offices" ? "departments" : "")
  const id = r.id ?? r.visit_id ?? r.spin_id
  const one = path + "/" + encodeURIComponent(String(id)),
    user = ["users", "employees"].includes(s.path)
  const subject = [
    r.name || r.title || r.full_name || (r.last_name ? r.last_name + " " + r.first_name : r.email) || s.title,
    id != null ? "№ " + id : "",
  ].join(" ")
  const act = (title: string, method: string, url: string, fields?: string, row?: Row) => (
    <button
      className="btn"
      onClick={() =>
        edit({
          title,
          method,
          path: url,
          fields,
          row,
          subject,
          workday: url.endsWith("/workdays"),
        })
      }
    >
      {title}
    </button>
  )
  const office = s.path === "offices"
  const tabs: Record<string, string> = office
    ? { departments: "Подразделения", "qr-devices": "QR-устройства", "": "Об офисе" }
    : user
      ? {
          "": "Профиль",
          ...(admin
            ? {
                calendar: "Посещения",
                wallet: "Баланс и операции",
                "game-activity": "Задания",
                ...(feature("inventory") ? { inventory: "Инвентарь" } : {}),
              }
            : {}),
          statistics: "Статистика",
          attendance: "Посещаемость",
        }
      : {}
  const initial = {
    ...r,
    department_id: r.department_id ?? (r.department as Row)?.id,
    office_id: r.office_id ?? (r.office as Row)?.id,
    manager_id: r.manager_id ?? (r.manager as Row)?.id,
  }
  const fields =
    s.path === "users"
      ? s.fields?.replace(" password", " reason!")
      : s.path === "office-visits"
        ? "check_in_at! check_out_at reason!"
        : s.path === "game-points"
          ? s.fields + " regenerate_qr"
          : s.fields
  return (
    <Card title={subject} close={close}>
      <div className="row-info">
        <div className="switches">
          {Object.entries(tabs).map(([key, title]) => (
            <button key={key} className="btn" aria-pressed={tab === key} onClick={() => open(key)}>
              {title}
            </button>
          ))}
        </div>
        <div className="controls">
          {admin && !tab && (id != null || s.path === "settings") && (
            <>
              {fields && act("Изменить", "PATCH", one, fields, initial)}
              {s.path === "office-visits" && r.status === "open" && !r.check_out_at && (
                <button
                  className="btn btn-red"
                  onClick={() =>
                    edit({
                      title: "Отметить выход",
                      method: "PATCH",
                      path: one,
                      subject,
                      fields: "reason!",
                      visit: "exit",
                    })
                  }
                >
                  Отметить выход
                </button>
              )}
              {s.path === "users" && (
                <>
                  {act("Сменить пароль", "POST", one + "/password", "password!")}
                  {act("Корректировка коинов", "POST", one + "/coin-adjustments", "amount! reason!")}
                  {feature("inventory") &&
                    act("Выдать предмет", "POST", one + "/inventory", "shop_item_id! reason!")}
                  {feature("inventory") &&
                    act(
                      "Отозвать предмет",
                      "DELETE",
                      one + "/inventory/{inventory_item_id}",
                      "inventory_item_id! reason!",
                    )}
                </>
              )}
              {["fortune-wheel/spins", "deliveries"].includes(s.path) &&
                r.delivery_status &&
                act("Изменить выдачу", "PATCH", one, "delivery_status! reason!", r)}
              {s.remove && act(s.path === "qr-devices" ? "Отозвать ключ" : "Удалить", "DELETE", one)}
            </>
          )}
        </div>
        {office && tab ? (
          <>
            {tab === "qr-devices" ? (
              <Devices officeId={Number(id)} />
            ) : (
              <List
                key={tab}
                section={sections(true).find((x) => x.path === tab)!}
                admin
                officeId={Number(id)}
              />
            )}
          </>
        ) : tab === "calendar" ? (
          <Calendar user={initial} edit={edit} />
        ) : tab ? (
          <Detail key={tab} path={one + "/" + tab} />
        ) : user && admin ? (
          <>
            <Detail path={one} />
            <RemoveRecord section={s.path} row={r} done={done} />
          </>
        ) : (
          <Data value={r} />
        )}
      </div>
    </Card>
  )
}
const switchable = ["offices", "users", "game-points", "tasks", "shop-items", "achievements", "milestones"]
function ActivitySwitch({ row, section, url }: { row: Row; section: string; url: string }) {
  const task = section === "tasks"
  const label = String(row.name ?? row.title ?? row.full_name ?? row.email ?? "№ " + row.id)
  const active = task && row.lifecycle != null ? row.lifecycle === "published" : Boolean(row.is_active)
  const change = useMutation({
    mutationFn: async (next: boolean) => {
      const body = task
        ? { lifecycle: next ? "published" : "disabled" }
        : section === "users"
          ? { is_active: next, reason: next ? "Активация сотрудника" : "Отключение сотрудника" }
          : { is_active: next }
      await api("/admin/" + section + "/" + row.id, "PATCH", body)
      adminChanged()
      await cache.refetchQueries({ queryKey: [url], type: "active" }, { cancelRefetch: false })
    },
  })
  return (
    <div className="activity-cell" onClick={(e) => e.stopPropagation()}>
      <label className="setting-switch">
        <input
          type="checkbox"
          role="switch"
          aria-label={"Активность · " + label}
          title={active ? "Отключить" : "Включить"}
          disabled={change.isPending}
          checked={change.isPending ? change.variables : active}
          onChange={(e) => change.mutate(e.target.checked)}
        />
      </label>
      {task && ["draft", "archived"].includes(String(row.lifecycle)) && (
        <small>{display(row.lifecycle)}</small>
      )}
      {change.error && <small role="alert">{change.error.message}</small>}
    </div>
  )
}
function PointGames({ point }: { point: Row }) {
  const games = useData<Row[]>("/admin/tasks")
  if (!games.data) return <small>{games.isError ? "Не удалось проверить игры" : "Проверяем игры…"}</small>
  const linked = records(games.data).filter(game =>
    ((game.game_points ?? []) as Row[]).some(link => link.id === point.id && link.link_active !== false) ||
    ((point.tasks ?? []) as Row[]).some(link => link.id === game.id && link.link_active !== false)
  )
  const enabled = linked.filter(game => game.is_active ?? game.lifecycle === "published")
  return <small>{!linked.length ? "Привяжите игру" : !enabled.length ? "Все игры выключены" : "Включено игр: " + enabled.length + " из " + linked.length}</small>
}

function List({ section: s, admin, officeId }: Props & { officeId?: number }) {
  const path = (admin ? "/admin/" : "/manager/") + (s.path === "wheel" ? "settings" : s.path)
  const [filters, set] = useState<Record<string, string>>(
      s.period ? { date_from: iso(-29), date_to: iso() } : {},
    ),
    [offset, page] = useState(0),
    [expanded, expand] = useState<string>(),
    [editing, edit] = useState<Action>(),
    [previous, remember] = useState<Action>(),
    [notice, say] = useState("")
  const params = new URLSearchParams(filters)
  if (s.paged) {
    params.set("limit", "20")
    params.set("offset", String(offset))
  }
  const url = path + (params.size ? "?" + params : "")
  const query = useData<Row | Row[]>(url),
    denied = query.error instanceof ApiError && query.error.status === 403 ? query.error : null,
    data = denied ? undefined : query.data
  const rows = records(data).filter(
    (r) => !officeId || r.office_id == null || Number(r.office_id) === officeId,
  )
  const total = officeId ? rows.length : Number((data as Row)?.total ?? rows.length)
  const switches = admin && switchable.includes(s.path)
  const columns = words(s.columns).filter((k) => rows.some((r) => r[k] != null))
  for (const k of Object.keys(rows[0] ?? {}))
    if (
      columns.length < 4 &&
      !columns.includes(k) &&
      !/(password|secret|key|token|qr_code)/.test(k) &&
      typeof rows[0][k] !== "object"
    )
      columns.push(k)
  if (denied)
    return (
      <section className="panel-content">
        <header>
          <div>
            <small>{s.group}</small>
            <h2>
              {s.path === "settings" ? "Общие правила" : s.path === "wheel" ? "Награды колеса" : s.title}
            </h2>
          </div>
        </header>
        <div role="alert" className="access-notice">
          <strong>Нет доступа к разделу</strong>
          <p>Проверьте, что у вашей учётной записи есть роль администратора.</p>
          <button className="btn" disabled={query.isFetching} onClick={() => void query.refetch()}>
            Проверить доступ
          </button>
        </div>
      </section>
    )
  if (s.path === "tasks" && editing)
    return (
      <GameForm
        row={editing.row ?? {}}
        close={(message) => {
          edit(undefined)
          if (message) {
            say(message)
            set({})
            page(0)
          }
        }}
      />
    )
  function removed(message: string) {
    expand(undefined)
    edit(undefined)
    remember(undefined)
    say(message)
    if (rows.length === 1 && offset > 0) page(Math.max(0, offset - 20))
  }
  function openRow(r: Row, i: number) {
    if (
      admin &&
      ["tasks", "game-points", "shop-items", "achievements", "milestones", "departments"].includes(s.path)
    ) {
      edit({
        title: s.title,
        subject: String(r.title ?? r.name ?? "№ " + r.id),
        row: { ...r, manager_id: r.manager_id ?? (r.manager as Row)?.id },
        path: path + "/" + r.id,
        method: "PATCH",
        fields: s.fields + (s.path === "game-points" ? " regenerate_qr" : ""),
      })
    } else expand(String(r.id ?? i))
  }
  const selected = expanded === undefined ? undefined : rows.find((r, i) => String(r.id ?? i) === expanded)
  function reset() {
    expand(undefined)
    say("")
  }
  return (
    <section className="panel-content">
      <header>
        <div>
          <small>{s.group}</small>
          <h2>{s.path === "settings" ? "Общие правила" : s.path === "wheel" ? "Награды колеса" : s.title}</h2>
        </div>
        <div className="controls">
          {s.csv && (
            <Download
              path={url}
              text="Скачать CSV"
              file={s.path.split("/").pop() + "-" + filters.date_from + ".csv"}
            />
          )}
          {admin && s.fields && s.path !== "settings" && (
            <button
              className="btn btn-red"
              onClick={() =>
                edit({
                  method: "POST",
                  title: "Создать · " + s.title,
                  path,
                  fields: s.path === "achievements" ? s.fields + " office_id" : s.fields,
                })
              }
            >
              {s.path === "tasks" ? "+ Создать игру" : "+ Создать"}
            </button>
          )}
        </div>
      </header>
      {s.path === "office-visits" && (
        <p>
          Чтобы отметить выход, выберите открытое посещение. Для прошедшего визита укажите время входа и
          выхода.
        </p>
      )}

      {s.path === "offices" && (
        <p>
          Выберите офис, чтобы управлять подразделениями и QR-устройствами. Введите ключ на{" "}
          <Link to="/office-display">офисном экране</Link>. QR посещения обновляется автоматически.
        </p>
      )}
      {s.path === "tasks" && (
        <p>Создайте черновик, привяжите его в разделе «Игровые точки» и включите игру здесь.</p>
      )}
      {(s.period || s.filters) && (
        <form
          className="filters"
          onSubmit={(e) => {
            e.preventDefault()
            const f = Object.fromEntries([...new FormData(e.currentTarget)].filter(([, v]) => v)) as Record<
              string,
              string
            >
            if (f.date_from && f.date_to && f.date_from > f.date_to) {
              say("Дата начала позже даты окончания")
              return
            }
            set(f)
            page(0)
            reset()
          }}
        >
          {words((s.period ? "date_from! date_to! " : "") + (s.filters || "")).map((k) =>
            s.path === "tasks" && k === "q" ? (
              <label key={k}>
                Поиск игры
                <input name="q" placeholder="Название игры" defaultValue={filters.q} />
              </label>
            ) : (
              <Field key={k} field={k} row={filters} filter />
            ),
          )}
          <button className="btn">Применить</button>
        </form>
      )}
      {notice && <p role="status">{notice}</p>}
      {s.path === "game-points" && (
        <p>Тумблер управляет видимостью точки. Для выдачи задания нужна включённая игра с вопросами или начало маршрута. Сервер учитывает лимиты и интервал повтора для каждого сотрудника.</p>
      )}
      <Loading query={query} />
      {data && (
        <>
          <div className="count" hidden={s.path === "settings" || s.path === "wheel"}>
            Записей · {total}
            {!Array.isArray(data) &&
              data.avg_dau != null &&
              " · В среднем активных за день " + display(data.avg_dau)}
          </div>
          {s.path === "settings" || s.path === "wheel" ? (
            <InlineSettings row={rows[0]} wheel={s.path === "wheel"} />
          ) : !rows.length ? (
            <p>Нет записей по заданным условиям</p>
          ) : (
            <>
              {["reports/metrics", "reports/activity"].includes(s.path) ? (
                <Charts rows={rows} />
              ) : s.path === "users" ? (
                <div className="staff-wrap">
                  <table className="staff">
                    <thead>
                      <tr>
                        {["Сотрудник", "Почта", "Роль", "Статус"].map((label) => (
                          <th key={label}>{label}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r, i) => (
                        <tr key={String(r.id)} onClick={() => openRow(r, i)}>
                          <td>
                            <button className="panel-row" aria-haspopup="dialog">
                              {String(
                                r.full_name ||
                                  [r.last_name, r.first_name, r.patronymic].filter(Boolean).join(" "),
                              )}
                            </button>
                          </td>
                          <td>{String(r.email ?? "—")}</td>
                          <td>{display(r.role)}</td>
                          <td>
                            <ActivitySwitch row={r} section={s.path} url={url} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="panel-list">
                  {rows.map((r, i) => (
                    <article className={switches ? "with-activity" : ""} key={String(r.id ?? i)}>
                      <button
                        className="panel-row"

                        aria-haspopup={s.path === "tasks" ? undefined : "dialog"}
                        onClick={() => openRow(r, i)}
                      >
                        {s.path === "tasks" ? (
                          <div className="game-list-entry">
                            <span className="game-format">{display(r.task_type)}</span>
                            <b>{String(r.title)}</b>
                            <small>
                              {String(
                                (r.questions as Row[])?.[0]?.text ||
                                  r.description ||
                                  (r.task_type === "route" ? "Три этапа маршрута" : ""),
                              )}
                            </small>
                            <small>
                              {r.reward_coins ? String(r.reward_coins) + " коинов" : "Награда по правилам"}
                            </small>
                          </div>
                        ) : (
                          columns
                            .filter((k) => !switches || !["is_active", "lifecycle"].includes(k))
                            .map((k) => (
                              <span key={k}>
                                <small>{fieldName(k)}</small>
                                <b>
                                  {s.path === "departments" && k === "manager"
                                    ? String((r.manager as Row)?.full_name ?? r.manager_name ?? "—")
                                    : display(r[k])}
                                </b>
                                {admin && s.path === "game-points" && k === "name" && <PointGames point={r} />}
                              </span>
                            ))
                        )}
                        <strong>›</strong>
                      </button>
                      {switches && <ActivitySwitch row={r} section={s.path} url={url} />}
                    </article>
                  ))}
                </div>
              )}
            </>
          )}
          {s.paged && (
            <Pager
              offset={offset}
              total={total}
              set={(n) => {
                page(n)
                reset()
              }}
            />
          )}
        </>
      )}
      {selected && (
        <Actions
          done={removed}
          key={expanded}
          close={() => expand(undefined)}
          section={s}
          admin={admin}
          r={selected}
          path={path}
          edit={edit}
        />
      )}
      {editing && (
        <Editor
          key={editing.method + editing.path + editing.title}
          action={editing}
          danger={admin && editing.method === "PATCH" && editing.row && s.path !== "users" ? <RemoveRecord section={s.path} row={editing.row} done={removed} /> : null}
          extras={
            editing.method === "PATCH" && editing.row?.id != null ? (
              <div className="controls">
                {s.path === "game-points" && (
                  <Download
                    point={String(editing.row.name)}
                    text="Скачать PNG"
                    path={editing.path + "/qr"}
                    file={"point-" + editing.row.id + ".png"}
                  />
                )}
                {s.path === "departments" && (
                  <button
                    type="button"
                    className="btn btn-red dept-delete"
                    onClick={() => {
                      remember(editing)
                      edit({
                        title: "Удалить",
                        method: "DELETE",
                        path: editing.path,
                        subject: editing.subject,
                      })
                    }}
                  >
                    Удалить
                  </button>
                )}
              </div>
            ) : null
          }
          close={(saved) => {
            edit(saved ? undefined : previous)
            remember(undefined)
            if (saved) {
              say("Изменения сохранены")
              if (!["offices", "users"].includes(s.path)) expand(undefined)
            }
          }}
        />
      )}
    </section>
  )
}
const groups = [
  ["Офис", "offices", "departments", "qr-devices"],
  ["Сотрудники", "users"],
  ["Игровые точки", "game-points"],
  ["Игры", "tasks"],
  ["Товары", "shop-items", "achievements", "deliveries"],
  ["Стрик дней", "milestones"],
  ["Колесо удачи", "wheel", "fortune-wheel/spins", "fortune-wheel/prizes"],
  [
    "Статистика",
    "reports/activity",
    "reports/metrics",
    "reports/users-summary",
    "reports/visits",
    "office-visits",
  ],
  ["Общие правила", "settings", "audit-log"],
]
export default function Console() {
  const admin = useMe().data!.role === "admin",
    list = sections(admin),
    slug = useParams()["*"]
  if (admin) list.push({ path: "wheel", title: "Награды", group: "Награды", columns: "" })
  const menu = admin
    ? groups.map(([title, ...paths]) => ({
        title,
        items: paths.map((p) => list.find((x) => x.path === p)).filter((x): x is Section => !!x),
      }))
    : list.map((x) => ({ title: x.title, items: [x] }))
  const group = menu.find((g) => g.items.some((x) => x.path === slug))
  const s = list.find((x) => x.path === slug)
  if (!s) return <Navigate replace to={"/admin/" + menu[0].items[0].path} />
  return (
    <div className="page console">
      <header>
        <div>
          <small>AR Game · Управление</small>
          <h1>{admin ? "Администрирование" : "Моя команда"}</h1>
        </div>
        <Link className="btn" to="/profile">
          В профиль
        </Link>
      </header>
      {!admin && <p>Только просмотр сотрудников своей структуры и отчётов</p>}
      <div className="console-grid">
        <nav aria-label="Управление">
          {menu.map((g) => (
            <NavLink
              key={g.title}
              end
              className={() => (group === g ? "active" : "")}
              to={"/admin/" + g.items[0].path}
            >
              {g.title}
            </NavLink>
          ))}
        </nav>
        <div className="admin-main">
          {group && group.items.length > 1 && group.title !== "Офис" && (
            <div className="switches">
              {group.items.map((x) => (
                <NavLink key={x.path} to={"/admin/" + x.path}>
                  {x.path === "shop-items" ? "Цифровые товары" : x.title}
                </NavLink>
              ))}
            </div>
          )}
          {s.path === "qr-devices" ? <Devices /> : <List section={s} key={s.path} admin={admin} />}
        </div>
      </div>
    </div>
  )
}
