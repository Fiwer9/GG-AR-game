import { Burst } from "../components/Effects"
import { useEffect, useState } from "react"
import { Head, Loading } from "../components/Layout"
import { useData, useMe, useAction, pay, coins, date, type S } from "../api/client"
import { ShopTabs } from "./ShopPage"
type Prize = S["WheelPrizeView"]
const colors = ["#ffd574", "#ef3124", "#242e48", "#fff4e8", "#c31f1e", "#f59b83", "#f8b649", "#80d7c0"]
function sectors(prizes: Prize[]) {
  const groups = new Map<string, { key: string; ids: string[]; labels: string[]; weight: number }>()
  for (const p of prizes) {
    const key = String(p.section ?? p.id)
    const g = groups.get(key) ?? { key, ids: [], labels: [], weight: 0 }
    g.ids.push(String(p.id))
    g.labels.push(p.label)
    g.weight += p.weight ?? 1
    groups.set(key, g)
  }
  const total = [...groups.values()].reduce((sum, g) => sum + g.weight, 0)
  let angle = 0
  return [...groups.values()]
    .filter((g) => g.weight > 0)
    .map((g, index) => {
      const start = angle
      angle += (360 * g.weight) / total
      return { ...g, start, end: angle, mid: (angle + start) / 2, color: colors[index % colors.length] }
    })
}
function DigitalPrize({ prize }: { prize: Prize }) {
  const inventory = useData<S["InventoryItemResponse"][]>("/me/inventory")
  const item = inventory.data?.find((i) => i.shop_item_id === prize.shop_item_id)
  return <strong>{item?.name || prize.label}</strong>
}

function WheelResult({ result, close }: { result: S["SpinResponse"]; close: () => void }) {
  const { prize, delivery_status } = result
  const empty = prize.type === "nothing"
  const physical = prize.type === "physical" || delivery_status === "pending"
  const digital = !physical && prize.type === "shop_item"
  return (
    <div role="status" className="wheel-result">
      <span>{empty ? "В этот раз без приза" : "Ваш выигрыш"}</span>
      {!empty &&
        (digital && prize.shop_item_id ? (
          <DigitalPrize prize={prize} />
        ) : (
          <strong>{prize.type === "coins" ? coins(prize.value) + " Альфа-коинов" : prize.label}</strong>
        ))}
      {physical && <p>{delivery_status === "delivered" ? "Приз выдан" : "Приз ожидает выдачи"}</p>}
      {digital && <p>Добавлено в инвентарь</p>}
      <button className="btn btn-red" onClick={close}>
        {empty ? "Закрыть" : "Забрать"}
      </button>
    </div>
  )
}
export function WheelPage() {
  const me = useMe().data!,
    q = useData<S["WheelStateResponse"]>("/fortune-wheel/state"),
    w = q.data
  const [angle, rotate] = useState(0),
    [running, set] = useState(false),
    [frozen, freeze] = useState<Prize[] | null>(null)
  const spin = useAction(() => pay<S["SpinResponse"]>(me.id, "/fortune-wheel/spins", {}))
  const parts = sectors(frozen ?? w?.prizes ?? [])
  useEffect(() => {
    if (!running) return
    const t = setTimeout(
      () => set(false),
      window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 3200,
    )
    return () => clearTimeout(t)
  }, [running])
  function play() {
    if (!w?.can_spin || running || spin.isPending) return
    const before = sectors(w.prizes)
    freeze(w.prizes)
    spin.mutate(undefined, {
      onSuccess: (r) => {
        const target =
          before.find((g) => g.ids.includes(String(r.prize.id))) ??
          before.find((g) => g.key === String(r.prize.section ?? r.prize.id))
        if (target) {
          // Keep the pointer inside the server-awarded sector, away from its edges.
          const stop = target.start + (target.end - target.start) * (0.18 + Math.random() * 0.64)
          const turns = 4 + Math.floor(Math.random() * 3)
          rotate((a) => a + turns * 360 + ((720 - stop - (a % 360)) % 360))
          set(true)
        }
      },
      onError: () => freeze(null),
    })
  }
  return (
    <div className="page">
      <Head title="Магазин" subtitle="Обменивайте Альфа-коины на награды" />
      <ShopTabs />
      <Loading query={q} />
      {w && (
        <div className="wheel-layout">
          <section className="card wheel-stage">
            <div className="real-wheel">
              {spin.data && !running && <Burst effect="confetti" />}
              <div
                className="wheel-disc"
                style={{
                  background: parts.length
                    ? "conic-gradient(" +
                      parts.map((g) => g.color + " " + g.start + "deg " + g.end + "deg").join(",") +
                      ")"
                    : "#eee",
                  transition: running ? undefined : "none",
                  transform: "rotate(" + angle + "deg)",
                }}
              >
                <svg
                  className="wheel-pointer"
                  viewBox="46 46 808 808"
                  aria-hidden="true"
                  style={{ transform: "rotate(" + -angle + "deg)" }}
                >
                  <path d="M419.5 28.5H480.5L453.3 90H446.7Z" fill="#141b2d" />
                  <circle cx="450" cy="50.5" r="9" fill="#fff" />
                  <path d="M450 88V370" stroke="#141b2d" strokeWidth="6.6" />
                </svg>
                {parts.map((g, i) => (
                  <span
                    key={g.key}
                    className={g.end - g.start < 14 ? "narrow" : undefined}
                    style={{
                      transform:
                        "translate(-50%,-50%) rotate(" +
                        g.mid +
                        "deg) translateY(-34cqw) rotate(" +
                        -g.mid +
                        "deg)",
                    }}
                  >
                    <b style={{ transform: "rotate(" + -angle + "deg)" }}>{i + 1}</b>
                  </span>
                ))}
              </div>
            </div>
          </section>
          <aside className="wheel-info">
            <section className="card wheel-panel rows">
              <div>
                Ваш баланс <strong>{coins(w.balance)}</strong>
              </div>
              <div>
                Следующая попытка <b>{w.is_free ? "Бесплатно" : (w.next_spin_price ?? "—")}</b>
              </div>
              <div>
                Осталось сегодня{" "}
                <b>
                  {w.spins_left_today} из {w.max_spins_per_day}
                </b>
              </div>
              <small>
                Новые попытки {date(w.resets_at)}
                {w.price_resets_at && " · Сброс цены " + date(w.price_resets_at)}
              </small>
              {!w.can_spin && (
                <p className="wheel-alert">
                  {!w.in_office && w.requires_office_presence
                    ? "Отметьте вход в офис"
                    : !w.spins_left_today
                      ? "Попытки закончились"
                      : (w.next_spin_price ?? 0) > w.balance
                        ? "Недостаточно коинов"
                        : "Колесо недоступно"}
                </p>
              )}
              <button
                className="btn btn-red wheel-spin"
                onClick={play}
                disabled={!w.can_spin || running || spin.isPending || !!spin.data || !parts.length}
              >
                {running || spin.isPending
                  ? "Вращение…"
                  : "Крутить " +
                    (w.is_free ? "бесплатно" : w.next_spin_price == null ? "" : "за " + w.next_spin_price)}
              </button>
              {spin.error && <p role="alert">{spin.error.message}</p>}
              {spin.data && !running && (
                <WheelResult
                  result={spin.data}
                  close={() => {
                    freeze(null)
                    spin.reset()
                  }}
                />
              )}
            </section>
            <section className="card wheel-details">
              <h2>{frozen ? "Шансы при вращении" : "Призы и шансы"}</h2>
              <ul className="chance-list">
                {parts.map((g, i) => (
                  <li key={g.key}>
                    {i + 1}. {g.labels.join(" / ")}{" "}
                    <b>{((g.end - g.start) / 3.6).toLocaleString("ru-RU", { maximumFractionDigits: 2 })}%</b>
                  </li>
                ))}
              </ul>
            </section>
          </aside>
        </div>
      )}
    </div>
  )
}
