import { useState } from "react"
import { useData } from "../api/client"
import { Loading } from "../components/Layout"
import { display, type Row } from "./model"
import { records } from "./data"

export function GameLinks({ point }: { point?: Row }) {
  const tasks = useData<Row[]>("/admin/tasks"),
    points = useData<Row[]>("/admin/game-points")
  const [search, set] = useState("")
  return (
    <fieldset>
      <legend>Игры и вопросы</legend>
      <Loading query={tasks} />
      <label>
        Поиск по названию
        <input type="search" value={search} onChange={(e) => set(e.target.value)} />
      </label>
      {records(tasks.data).map((t) => {
        const links = ((t.game_points ?? []) as Row[]).filter((p) => p.link_active !== false)
        const current =
          links.some((p) => p.id === point?.id) ||
          ((point?.tasks ?? []) as Row[]).some((a) => a.id === t.id && a.link_active !== false)
        const id = String(t.id)
        const route = t.task_type === "route"
        const order = links.map((p) => (p.id === point?.id ? "here" : p.id))
        return (
          <div
            key={id}
            style={{
              display: String(t.title).toLowerCase().includes(search.toLowerCase()) ? "block" : "none",
            }}
          >
            <label className="check">
              <input type="checkbox" name={route ? "route" : "game"} value={id} defaultChecked={current} />
              {String(t.title)} · {display(t.task_type)} ·{" "}
              {display(t.lifecycle ?? (t.is_active ? "published" : "disabled"))}
            </label>
            {route ? (
              <>
                <input type="hidden" name={"order" + id} value={order.join(",")} />
                <div className="route-order">
                  <small>Задайте три этапа. Для переноса маршрута замените текущую точку другой.</small>
                  {[0, 1, 2].map((n) => (
                    <label key={n}>
                      Этап {n + 1}
                      <select
                        name={"step" + id}
                        key={String(points.data?.length)}
                        defaultValue={String(order[n] ?? (n === 0 && !current ? "here" : ""))}
                      >
                        <option value="">Выберите точку</option>
                        <option value="here">Текущая точка</option>
                        {records(points.data)
                          .filter((p) => p.id !== point?.id)
                          .map((p) => (
                            <option key={String(p.id)} value={String(p.id)}>
                              {String(p.name)}
                            </option>
                          ))}
                      </select>
                    </label>
                  ))}
                </div>
              </>
            ) : (
              current && <input type="hidden" name="linked" value={id} />
            )}
          </div>
        )
      })}
      {tasks.data && !records(tasks.data).length && <p>Сначала создайте игру в разделе «Игры».</p>}
    </fieldset>
  )
}
