import { useState } from "react"
import { Head, Loading } from "../components/Layout"
import { feature, useData } from "../api/client"
import { Link } from "react-router-dom"
export function LeaderboardPage() {
  return (
    <div className="page">
      <Head title="Рейтинг офиса" subtitle="Места по проценту посещаемости" />
      <section className="card ledger">
        {feature("ranking") ? <Table /> : <p>Рейтинг пока недоступен</p>}
        <Link className="btn" to="/profile">
          В профиль
        </Link>
      </section>
    </div>
  )
}
function Table() {
  const [period, set] = useState("week")
  const q = useData<{
    items: {
      rank: number
      name: string
      attendance_percent: number
      coins_earned: number
      tasks_completed: number
      is_me: boolean
    }[]
  }>("/leaderboard?period=" + period)
  return (
    <>
      <select
        className="period-picker"
        aria-label="Период"
        value={period}
        onChange={(e) => set(e.target.value)}
      >
        <option value="week">Неделя</option>
        <option value="month">Месяц</option>
        <option value="three_years">Три года</option>
      </select>
      <Loading query={q} />
      {q.data?.items.length === 0 && <p>Пока нет участников</p>}
      {q.data?.items.map((r, i) => (
        <p key={i}>
          <span>
            {r.rank}. {r.name} {r.is_me && "· Вы"}
            <br />
            <small>
              Заданий {r.tasks_completed} · Коинов {r.coins_earned}
            </small>
          </span>
          <b>{r.attendance_percent}%</b>
        </p>
      ))}
    </>
  )
}
