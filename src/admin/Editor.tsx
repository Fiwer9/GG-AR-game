import { backdropClick } from "../components/backdrop"
import { Department } from "./Department"
import { gameChanges, records, membershipChanges } from "./data"
import { GameLinks } from "./GameLinks"

import { categories, categoryName } from "../categories"

import { useData } from "../api/client"
import { useState, useRef, useEffect } from "react"
import { api, adminChanged } from "../api/client"
import { useMutation } from "@tanstack/react-query"
import { names, options, display, words, type Row } from "./model"
export type Action = {
  title: string
  path: string
  method: string
  fields?: string
  row?: Row

  subject?: string
  visit?: "entry" | "exit" | "history"
  workday?: boolean
}
const booleans = words("is_active is_workday regenerate_qr")
const numeric = words(
  "department_id user_id office_id manager_id price amount point_id reward_coins required_days daily_game_coin_limit stock required shop_item_id inventory_item_id",
)

const plurals = new Intl.PluralRules("ru")
function MerchRequirement({ row }: { row?: Row }) {
  const [count, setCount] = useState(String(row?.required ?? ""))
  const form = plurals.select(Number(count))
  const days = form === "one" ? "день посещения" : form === "few" ? "дня посещения" : "дней посещения"
  const tasks =
    form === "one" ? "выполненное задание" : form === "few" ? "выполненных задания" : "выполненных заданий"
  return (
    <div className="merch-requirement" role="group" aria-label="Условие получения">
      <span>Для получения нужно *</span>
      <div>
        <input
          aria-label="Количество"
          required
          type="number"
          min="0"
          step="1"
          name="required"
          value={count}
          onChange={(e) => setCount(e.target.value)}
        />
        <select
          aria-label="Единица измерения"
          required
          name="metric"
          defaultValue={String(row?.metric ?? "tasks_completed")}
        >
          <option value="tasks_completed">{tasks}</option>
          <option value="participation_days">{days}</option>
        </select>
      </div>
    </div>
  )
}
function CategoryInput({ value }: { value: string }) {
  const [custom, setCustom] = useState(!!value && !Object.hasOwn(categories, value))
  return (
    <>
      <select
        name={custom ? undefined : "category"}
        defaultValue={custom ? "__custom" : value}
        onChange={(e) => setCustom(e.target.value === "__custom")}
      >
        <option value="">Без категории</option>
        {Object.keys(categories).map((code) => (
          <option key={code} value={code}>
            {categoryName(code)}
          </option>
        ))}
        <option value="__custom">Другая категория</option>
      </select>
      {custom && (
        <input
          name="category"
          aria-label="Название категории"
          defaultValue={Object.hasOwn(categories, value) ? "" : value}
          required
        />
      )}
    </>
  )
}
function localTime(v: unknown) {
  if (!v) return ""
  const d = new Date(String(v))
  return Number.isFinite(+d) ? new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16) : ""
}
const resources: Record<string, string> = {
  office_id: "offices",
  department_id: "departments",
  manager_id: "users?limit=50",
  user_id: "users?limit=50",
  point_id: "game-points",
  game_point_ids: "game-points",
  shop_item_id: "shop-items",
}
function PickResource({ field, value, required }: { field: string; value: string; required: boolean }) {
  const q = useData<Row[]>("/admin/" + resources[field])
  const list = records(q.data)
  const labels: Record<string, string> = {
    office_id: "Офис",
    department_id: "Подразделение",
    shop_item_id: "Товар",
  }
  return (
    <label>
      {labels[field]}
      {required ? " *" : ""}
      <select name={field} required={required} defaultValue={value}>
        <option value="">{required ? "Выберите из списка" : "Не указано"}</option>
        {value && !list.some((r) => String(r.id) === value) && <option value={value}>№ {value}</option>}
        {list.map((r) => (
          <option key={String(r.id)} value={String(r.id)}>
            {String(r.name)}
          </option>
        ))}
      </select>
      {q.error && <small>{q.error.message}</small>}
    </label>
  )
}
function References({ field }: { field: string }) {
  const query = useData<Row[] | { items: Row[] }>("/admin/" + resources[field])
  const list = Array.isArray(query.data) ? query.data : (query.data?.items ?? [])
  if (field === "game_point_ids") return <small>{list.map((r) => r.id + " · " + r.name).join(" / ")}</small>
  return (
    <datalist id={"refs-" + field}>
      {list.map((r) => (
        <option key={String(r.id)} value={String(r.id)}>
          {String(r.name ?? r.last_name + " " + r.first_name)}
        </option>
      ))}
    </datalist>
  )
}
export function Field({ field, row = {}, filter = false }: { field: string; row?: Row; filter?: boolean }) {
  const key = field.replace("!", ""),
    v = row[key],
    required = field.endsWith("!"),
    bool = booleans.includes(key)
  const type = numeric.includes(key)
    ? "number"
    : key === "password"
      ? "password"
      : key === "email"
        ? "email"
        : key.startsWith("date_") || key === "work_date"
          ? "date"
          : key.startsWith("check_")
            ? "datetime-local"
            : key.startsWith("planned_")
              ? "time"
              : "text"
  const props = { name: key, required }
  const value = v ?? (key === "timezone" ? "Asia/Yekaterinburg" : key === "reward_coins" ? 0 : "")
  if (["office_id", "department_id", "shop_item_id"].includes(key))
    return <PickResource field={key} required={required} value={String(value)} />
  if (bool && !filter)
    return (
      <label className="check">
        <input
          type="checkbox"
          name={key}
          defaultChecked={Boolean(v ?? (key === "is_active" || key === "is_workday"))}
        />
        {names[key]}
      </label>
    )
  return (
    <label>
      {names[key] || key}
      {required ? " *" : ""}
      {key === "category" ? (
        <CategoryInput value={String(v ?? "")} />
      ) : options[key] || bool ? (
        <select {...props} defaultValue={String(v ?? (filter ? "" : words(options[key])[0]))}>
          {filter && <option value="">Все</option>}
          {(bool ? ["true", "false"] : words(options[key])).map((x) => (
            <option key={x} value={x}>
              {bool ? (x === "true" ? "Да" : "Нет") : display(x)}
            </option>
          ))}
        </select>
      ) : key === "description" ? (
        <textarea {...props} rows={2} defaultValue={String(value)} />
      ) : (
        <input
          {...props}
          list={!filter && resources[key] ? "refs-" + key : undefined}
          type={type}
          autoComplete={key === "password" ? "new-password" : "off"}
          minLength={key === "password" ? 8 : ["reason", "absence_reason"].includes(key) ? 3 : undefined}
          min={type === "number" && key !== "amount" ? (key.endsWith("_id") ? 1 : 0) : undefined}
          defaultValue={type === "datetime-local" ? localTime(v) : String(value)}
        />
      )}
      {!filter && resources[key] && <References field={key} />}
    </label>
  )
}
function payload(a: Action, f: FormData, links = false) {
  if (!a.fields) return undefined
  const b: Row = {}
  for (const field of words(a.fields)) {
    const k = field.replace("!", "")

    const raw = String(f.get(k) ?? ""),
      v = k === "password" ? raw : raw.trim()
    if (booleans.includes(k)) {
      b[k] = f.has(k)
      continue
    }
    if (!v) {
      if (field.endsWith("!")) throw Error("Заполните поле «" + names[k] + "»")
      if (a.row?.[k] != null) b[k] = null
      continue
    }
    if (k === "game_point_ids") {
      const ids = v.split(/[,\s]+/).map(Number)
      if (
        ids.some((x) => !Number.isInteger(x) || x <= 0) ||
        new Set(ids).size !== ids.length ||
        (a.path.endsWith("route-points") && ids.length !== 3)
      )
        throw Error("Укажите разные положительные ID. Для маршрута нужны три точки.")
      b[k] = ids
    } else if (k === "amount" && !Number(v)) throw Error("Сумма не может быть нулевой")
    else b[k] = numeric.includes(k) ? Number(v) : k.startsWith("check_") ? new Date(v).toISOString() : v
  }
  if (b.date_from && b.date_to && String(b.date_from) > String(b.date_to)) throw Error("Проверьте даты")
  if (b.check_in_at && b.check_out_at && String(b.check_in_at) >= String(b.check_out_at))
    throw Error("Выход должен быть позже входа")
  if (a.method === "PATCH" && a.row) {
    for (const [k, v] of Object.entries(b)) {
      if (k === "reason") continue
      if (
        JSON.stringify(a.row[k]) === JSON.stringify(v) ||
        (k.startsWith("check_") && localTime(a.row[k]) === localTime(v))
      )
        delete b[k]
    }
    if (a.path.startsWith("/admin/achievements/") && "stock" in b) {
      if (a.row.revision == null) throw Error("Обновите список мерча перед изменением остатка.")
      b.revision = a.row.revision
    }
    if (!links && !Object.keys(b).some((k) => k !== "reason")) throw Error("Сначала измените данные")
  }
  if (a.visit === "exit") b.check_out_at = new Date().toISOString()
  if (a.visit === "entry" || a.visit === "history") b.user_id = a.row?.user_id
  if (a.visit === "entry") b.check_in_at = new Date().toISOString()
  if (a.workday) {
    const { reason, ...day } = b
    return { items: [day], reason }
  }
  return b
}
export function Editor({
  action: a,
  close,
  extras,
  danger,
}: {
  danger?: React.ReactNode
  extras?: React.ReactNode
  action: Action
  close: (saved: boolean) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  const [error, warn] = useState(""),
    [confirm, ask] = useState(false)
  const department = a.path.startsWith("/admin/departments") && a.method !== "DELETE"
  const point = a.path.startsWith("/admin/game-points") && a.method !== "DELETE"
  const [partial, block] = useState(false)
  const mutation = useMutation({
    mutationFn: async ({ b, changes }: { b: Row | undefined; changes: ReturnType<typeof gameChanges> }) => {
      const url = a.path.replace(/\{(\w+)\}/g, (_, k: string) => {
        const value = b?.[k]
        if (b) delete b[k]
        return encodeURIComponent(String(value))
      })
      const response =
        (point || department) && a.method === "PATCH" && !Object.keys(b ?? {}).length
          ? a.row
          : await api<Row>(url, a.method, b && Object.keys(b).length ? b : undefined)
      if (changes.length) {
        try {
          const id = Number(a.row?.id ?? response?.id ?? response?.game_point_id)
          if (!id) throw Error("Сервер не вернул номер записи.")
          for (const change of changes) await change(id)
        } catch (e) {
          adminChanged()
          block(true)
          if (department)
            throw Error(
              "Не все изменения состава сохранены. Откройте подразделение заново и проверьте список. " +
                (e as Error).message,
            )
          throw Error(
            "Не все игры сохранены. Откройте точку заново и проверьте привязки. " + (e as Error).message,
          )
        }
      }
      return response
    },
    gcTime: 0,
    onError: () => {
      if (a.path.includes("/achievements/")) adminChanged()
    },
    onSuccess: (data) => {
      adminChanged()
      if (!data?.temporary_password) close(true)
    },
  })

  const secret = mutation.data?.temporary_password
  return (
    <dialog
      onClick={backdropClick(() => {
        if (!mutation.isPending) close(mutation.isSuccess)
      })}
      className="panel-dialog"
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault()
        if (!mutation.isPending) close(mutation.isSuccess)
      }}
      aria-label={a.title}
    >
      <h2>{a.title}</h2>
      {!department && <p>{a.subject}</p>}
      {!department && !mutation.isPending && !secret && extras}
      {(a.visit === "entry" || a.visit === "exit") && (
        <p>Будет записано время подтверждения. Укажите причину ручной отметки.</p>
      )}
      {secret ? (
        <>
          <p>Скопируйте сейчас. После закрытия значение будет скрыто.</p>
          <code>{String(secret)}</code>
          <button className="btn" onClick={() => close(true)}>
            Закрыть
          </button>
        </>
      ) : (
        <form
          onChange={() => ask(false)}
          onSubmit={(e) => {
            e.preventDefault()
            if (mutation.isPending) return
            try {
              const f = new FormData(e.currentTarget),
                changes = point ? gameChanges(f) : department ? membershipChanges(f) : []
              const b = payload(a, f, changes.length > 0)
              warn("")
              if (!confirm) {
                ask(true)
                return
              }
              mutation.mutate({ b, changes })
            } catch (err) {
              warn((err as Error).message)
            }
          }}
        >
          <fieldset className="panel-fields" disabled={mutation.isPending}>
            {words(a.fields).map((k) => {
              if (department && k === "manager_id") return <Department key={k} row={a.row} />
              if (a.path.startsWith("/admin/achievements")) {
                if (k === "metric!") return null
                if (k === "required!") return <MerchRequirement key={k} row={a.row} />
              }
              return <Field key={k} field={k} row={a.row} />
            })}
            {point && <GameLinks point={a.row} />}
          </fieldset>
          {confirm && (
            <p role="status">Подтвердите действие «{a.title}». Проверьте данные перед отправкой.</p>
          )}
          {(error || mutation.error) && <p role="alert">{error || mutation.error?.message}</p>}
          <footer>
            {!mutation.isPending && !partial && danger}
            <button type="button" disabled={mutation.isPending} className="btn" onClick={() => close(false)}>
              Отмена
            </button>
            <button className="btn btn-red" disabled={mutation.isPending || partial}>
              {mutation.isPending ? "Отправка…" : confirm ? "Подтвердить" : "Проверить"}
            </button>
            {department && !mutation.isPending && !partial && extras}
          </footer>
        </form>
      )}
    </dialog>
  )
}
