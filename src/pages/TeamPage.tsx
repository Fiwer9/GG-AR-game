import { useState } from "react"
import { Head, Loading } from "../components/Layout"
import { useData, useMe, type S } from "../api/client"
type Staff = { id: number; first_name: string; last_name: string; email: string }
function Summary({ path }: { path: string }) {
  const stats = useData<S["StatisticsResponse"]>(path + "/statistics")
  const visits = useData<{ weeks: { week_start: string; status: string }[] }>(path + "/attendance")
  return (
    <section className="card ledger">
      <Loading query={stats} />
      {stats.data && (
        <>
          <p>
            Заданий <b>{stats.data.tasks_completed}</b>
          </p>
          <p>
            Посещений <b>{stats.data.office_visits}</b>
          </p>
          <p>
            Дней участия <b>{stats.data.participation_days}</b>
          </p>
        </>
      )}
      <h2>Посещения по неделям</h2>
      <Loading query={visits} />
      {visits.data?.weeks.map((w) => (
        <p key={w.week_start}>
          {w.week_start} · {w.status}
        </p>
      ))}
    </section>
  )
}
export function TeamPage() {
  const me = useMe().data!
  const path = me.role === "admin" ? "/admin/users" : "/manager/employees"
  const [q, set] = useState(""),
    [offset, page] = useState(0),
    [selected, select] = useState<number>()
  const users = useData<{ items: Staff[]; total: number }>(
    path + "?limit=20&offset=" + offset + "&q=" + encodeURIComponent(q),
  )
  return (
    <div className="page">
      <Head title="Сотрудники" subtitle={me.role === "admin" ? "Администратор" : "Моя команда"} />
      <form
        className="shop-toolbar"
        onSubmit={(e) => {
          e.preventDefault()
          set(String(new FormData(e.currentTarget).get("q")))
          page(0)
          select(undefined)
        }}
      >
        <input name="q" aria-label="Поиск сотрудников" placeholder="Фамилия или почта" />
        <button className="btn btn-red">Найти</button>
      </form>
      <section className="card ledger">
        <Loading query={users} />
        {users.data?.total === 0 && <p>Сотрудники не найдены</p>}
        {users.data?.items.map((u) => (
          <div key={u.id}>
            <p>
              {u.last_name} {u.first_name} · {u.email}
              <button className="btn" onClick={() => select(selected === u.id ? undefined : u.id)}>
                {selected === u.id ? "Скрыть" : "Статистика"}
              </button>
            </p>
            {selected === u.id && <Summary path={path + "/" + u.id} />}
          </div>
        ))}
        {offset > 0 && (
          <button className="btn" onClick={() => page(offset - 20)}>
            Назад
          </button>
        )}{" "}
        {users.data && users.data.total > offset + 20 && (
          <button className="btn" onClick={() => page(offset + 20)}>
            Далее
          </button>
        )}
      </section>
    </div>
  )
}
