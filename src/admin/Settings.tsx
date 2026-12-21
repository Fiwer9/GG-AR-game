import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { api, adminChanged, cache, useData } from "../api/client"
import { names, type Row } from "./model"
import { records } from "./data"

function Switch({
  label,
  checked,
  change,
}: {
  label: string
  checked: unknown
  change: (v: boolean) => void
}) {
  return (
    <label className="setting-switch">
      {label}
      <input type="checkbox" role="switch" checked={!!checked} onChange={(e) => change(e.target.checked)} />
    </label>
  )
}

function Rules({ value, save }: { value: Row; save: (r: Row) => void }) {
  return (
    <>
      <div className="setting-top">
        <label>
          Дневной лимит коинов за игры
          <input
            name="daily_game_coin_limit"
            type="number"
            min="0"
            required
            value={String(value.daily_game_coin_limit ?? "")}
            onChange={(e) =>
              save({ ...value, daily_game_coin_limit: e.target.value === "" ? "" : +e.target.value })
            }
          />
        </label>
        <Switch
          label="Самостоятельная регистрация"
          checked={value.self_registration_enabled}
          change={(enabled) => save({ ...value, self_registration_enabled: enabled })}
        />
      </div>
      <div className="rule-columns">
        {["rewards", "cooldown_days"]
          .filter((k) => value[k])
          .map((group) => {
            const rewards = group === "rewards",
              fields = value[group] as Row
            return (
              <section className="rule-group" key={group}>
                <header>
                  <h3>{rewards ? "Награды за игры" : "Интервалы повтора"}</h3>
                  <small>{rewards ? "Альфа-коины" : "Дни"}</small>
                </header>
                {Object.entries(fields).map(([k, v]) => (
                  <label key={k}>
                    {!rewards && k === "question" ? "Вопрос" : (names[k] ?? "Другие игры")}
                    <input
                      type="number"
                      name={group + "." + k}
                      required
                      min="0"
                      max={rewards ? 1000 : 3650}
                      value={String(v)}
                      onChange={(e) =>
                        save({
                          ...value,
                          [group]: { ...fields, [k]: e.target.value === "" ? "" : +e.target.value },
                        })
                      }
                    />
                  </label>
                ))}
              </section>
            )
          })}
      </div>
    </>
  )
}

export function InlineSettings({ row, wheel }: { row: Row; wheel: boolean }) {
  const [revision, resetWheel] = useState(0)
  const [draft, set] = useState<Row>()
  const [original, start] = useState<Row>()
  const value = draft ?? row
  const keys = wheel
    ? ["fortune_wheel"]
    : ["daily_game_coin_limit", "self_registration_enabled", "rewards", "cooldown_days"]
  const changed = (a: Row, b: Row, k: string) => JSON.stringify(a[k]) !== JSON.stringify(b[k])
  const dirty = keys.filter((k) => changed(value, original ?? row, k))
  const conflict = original && dirty.some((k) => changed(original, row, k))
  const mutation = useMutation({
    mutationFn: async () => {
      const patch = Object.fromEntries(dirty.map((k) => [k, value[k]]))
      const updated = await api<Row>("/admin/settings", "PATCH", {
        ...patch,
        reason: wheel ? "Настройка колеса удачи" : "Изменение общих правил",
      })
      await cache.cancelQueries({ queryKey: ["/admin/settings"] })
      cache.setQueryData(["/admin/settings"], { ...row, ...patch, ...updated })
    },
    onSuccess: () => {
      resetWheel((n) => n + 1)
      set(undefined)
      start(undefined)
      adminChanged()
    },
  })
  function save(next: Row) {
    if (!original) start(row)
    set(next)
    mutation.reset()
  }
  if (wheel && !value.fortune_wheel) return <p>Сервер не вернул настройки колеса.</p>
  const invalid = wheel && !((value.fortune_wheel as Row).prizes as Row[]).some((p) => p.is_active)
  return (
    <form
      className="inline-settings"
      onSubmit={(e) => {
        e.preventDefault()
        if (dirty.length && !mutation.isPending && !invalid && !conflict) mutation.mutate()
      }}
    >
      <fieldset disabled={mutation.isPending}>
        {wheel ? (
          <Wheel
            key={revision}
            value={value.fortune_wheel as Row}
            save={(w) => save({ ...value, fortune_wheel: w })}
          />
        ) : (
          <Rules value={value} save={save} />
        )}
      </fieldset>
      <div className="settings-save">
        {conflict ? (
          <div role="alert">
            Настройки уже изменились.{" "}
            <button
              className="btn"
              type="button"
              onClick={() => {
                resetWheel((n) => n + 1)
                set(undefined)
                start(undefined)
                mutation.reset()
              }}
            >
              Загрузить новые значения
            </button>
          </div>
        ) : invalid ? (
          <span role="alert">Включите хотя бы одну награду.</span>
        ) : mutation.error ? (
          <span role="alert">{mutation.error.message}</span>
        ) : mutation.isSuccess ? (
          <span role="status">Изменения сохранены</span>
        ) : (
          <small>{dirty.length ? "Есть несохранённые изменения" : ""}</small>
        )}
        <button
          type="submit"
          className="btn btn-red"
          disabled={!dirty.length || mutation.isPending || conflict || invalid}
        >
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </button>
      </div>
    </form>
  )
}

function Wheel({ value: w, save }: { value: Row; save: (r: Row) => void }) {
  const [removed, remember] = useState<{ prize: Row; index: number }[]>([])
  const items = useData<Row[]>("/admin/shop-items")
  const prizes = w.prizes as Row[],
    prices = w.prices as number[]
  const update = (i: number, patch: Row) =>
    save({ ...w, prizes: prizes.map((r, j) => (i === j ? { ...r, ...patch } : r)) })
  return (
    <>
      <div className="setting-top">
        <label>
          Попыток в день
          <input
            required
            type="number"
            min="1"
            name="max_spins_per_day"
            value={String(w.max_spins_per_day)}
            onChange={(e) => save({ ...w, max_spins_per_day: e.target.value === "" ? "" : +e.target.value })}
          />
        </label>
        <Switch
          label="Только в офисе"
          checked={w.require_office_presence}
          change={(v) => save({ ...w, require_office_presence: v })}
        />
      </div>
      <section className="prices">
        <h3>Стоимость попыток в коинах</h3>
        <div className="price-line">
          {prices.map((v, i) => (
            <label key={i}>
              Попытка {i + 1}
              <input
                type="number"
                required
                min="0"
                value={v}
                onChange={(e) =>
                  save({
                    ...w,
                    prices: prices.map((n, j) =>
                      i === j ? (e.target.value === "" ? "" : +e.target.value) : n,
                    ),
                  })
                }
              />
            </label>
          ))}
          <button
            type="button"
            className="btn"
            disabled={prices.length >= 100}
            onClick={() => save({ ...w, prices: [...prices, prices.at(-1)] })}
          >
            + Добавить цену
          </button>
          <button
            type="button"
            className="btn"
            disabled={prices.length <= 1}
            onClick={() => save({ ...w, prices: prices.slice(0, -1) })}
          >
            Убрать последнюю
          </button>
        </div>
        <small>Если попыток больше, для них действует последняя цена.</small>
      </section>
      <h3>Призы</h3>
      <p>Чем выше вес, тем чаще выпадает приз. Пустой лимит означает неограниченный запас.</p>
      {removed.map(({ prize, index }) => (
        <div className="removed-prize" key={String(prize.id)}>
          <span>«{String(prize.label || "Новый приз")}» будет удалён после сохранения</span>
          <button
            type="button"
            className="btn"
            onClick={() => {
              const next = [...prizes]
              next.splice(index, 0, prize)
              save({ ...w, prizes: next })
              remember(removed.filter((item) => item.prize !== prize))
            }}
          >
            Вернуть
          </button>
        </div>
      ))}
      <div className="prize-grid">
        {prizes.map((r, i) => {
          const set = (key: string, v: unknown) => update(i, { [key]: v })
          return (
            <section className="prize-card" key={String(r.id)}>
              <div className="prize-head">
                <Switch
                  label={"Приз № " + (i + 1)}
                  checked={r.is_active}
                  change={(v) => set("is_active", v)}
                />
                <button
                  type="button"
                  className="remove-prize"
                  aria-label={"Удалить награду " + (r.label || i + 1)}
                  title="Удалить награду"
                  onClick={() => {
                    remember([...removed, { prize: r, index: i }])
                    save({ ...w, prizes: prizes.filter((_, j) => j !== i) })
                  }}
                >
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M3 6h18M9 6V3h6v3m4 0-.9 14a1 1 0 0 1-1 1H6.9a1 1 0 0 1-1-1L5 6m5 4v7m4-7v7" />
                  </svg>
                </button>
              </div>
              <label>
                Название
                <input
                  required
                  maxLength={200}
                  value={String(r.label)}
                  onChange={(e) => set("label", e.target.value)}
                />
              </label>
              <label>
                Тип награды
                <select
                  value={String(r.type)}
                  onChange={(e) =>
                    update(i, {
                      type: e.target.value,
                      shop_item_id: null,
                      value: e.target.value === "coins" ? 10 : 0,
                    })
                  }
                >
                  <option value="coins">Альфа-коины</option>
                  <option value="shop_item">Цифровой товар</option>
                  <option value="physical">Физический приз</option>
                  <option value="nothing">Без выигрыша</option>
                </select>
              </label>
              {r.type === "shop_item" && (
                <label>
                  Товар
                  <select
                    required={r.id !== "digital"}
                    value={String(r.shop_item_id ?? "")}
                    onChange={(e) => set("shop_item_id", Number(e.target.value) || null)}
                  >
                    <option value="">{r.id === "digital" ? "Случайный товар" : "Выберите товар"}</option>
                    {records(items.data).map((t) => (
                      <option key={String(t.id)} value={String(t.id)}>
                        {String(t.name)}
                      </option>
                    ))}
                  </select>
                  {items.error?.message}
                </label>
              )}
              {["weight", "quantity_limit", "section", ...(r.type === "coins" ? ["value"] : [])].map((k) => (
                <label key={k}>
                  {k === "value" ? "Коины" : k === "section" ? "Сектор от 1 до 8" : names[k]}
                  <input
                    type="number"
                    min={k === "quantity_limit" ? 0 : 1}
                    max={k === "section" ? 8 : k === "value" ? 100000 : undefined}
                    required={k === "value" || k === "weight"}
                    value={String(r[k] ?? "")}
                    onChange={(e) => set(k, e.target.value === "" ? null : +e.target.value)}
                  />
                </label>
              ))}
              <label>
                Период лимита
                <select
                  value={String(r.limit_period ?? "total")}
                  onChange={(e) => set("limit_period", e.target.value)}
                >
                  <option value="total">За всё время</option>
                  <option value="year">За год</option>
                </select>
              </label>
              <Switch
                label="Сброс цены после выигрыша"
                checked={r.resets_price}
                change={(v) => set("resets_price", v)}
              />
            </section>
          )
        })}
      </div>
      <button
        className="btn"
        type="button"
        onClick={() =>
          save({
            ...w,
            prizes: [
              ...prizes,
              {
                id: "prize_" + crypto.randomUUID(),
                label: "",
                type: "coins",
                weight: 1,
                value: 10,
                is_active: true,
              },
            ],
          })
        }
      >
        + Добавить награду
      </button>
    </>
  )
}
