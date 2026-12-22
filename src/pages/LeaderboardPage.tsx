import { prose } from "../typography"
import { useState } from "react"
import { Head, Loading } from "../components/Layout"
import { coins, useData, useMe } from "../api/client"

type Entry = {
  rank: number
  name: string
  attendance_percent: number
  coins_earned: number
  tasks_completed: number
  is_me: boolean
}
const periods = { week: "Неделя", month: "Месяц", three_years: "Последние 3 года" }
function Avatar({ leader, large }: { leader: Entry; large?: boolean }) {
  const tones = ["blue", "violet", "orange", "green", "lilac", "pink", "gray"]
  const tone = leader.is_me && !large ? "red" : tones[(leader.rank - 1) % tones.length]
  return (
    <span className={"lb-avatar tone-" + tone + (large ? " lg" : "")}>
      {leader.name
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map((n) => n[0])
        .join("")
        .toUpperCase()}
      {large && (
        <span className={"medal " + (["", "gold", "silver", "bronze"][leader.rank] ?? "")}>
          {leader.rank}
        </span>
      )}
    </span>
  )
}
export function LeaderboardPage() {
  const [periodId, setPeriodId] = useState("week")
  const office = useMe().data?.office_name
  const q = useData<{ items: Entry[] }>("/leaderboard?period=" + periodId)
  const leaders = [...(q.data?.items ?? [])].sort((a, b) => a.rank - b.rank)
  const total = leaders.length
  const place = leaders.find((l) => l.is_me)?.rank
  const podium = leaders.slice(0, 3)
  if (podium.length === 3 && podium[0].rank !== podium[1].rank)
    [podium[0], podium[1]] = [podium[1], podium[0]]
  const rest = leaders.slice(3)
  return (
    <div className="page leaders">
      <Head title="Таблица лидеров" subtitle="Рейтинг посещаемости офиса" />
      <div className="leader-tools">
        <div className="period-switch" role="group" aria-label="Период рейтинга">
          {Object.entries(periods).map(([id, label]) => (
            <button
              key={id}
              value={id}
              aria-pressed={id === periodId}
              className={id === periodId ? "on" : ""}
              onClick={() => setPeriodId(id)}
            >
              {label}
            </button>
          ))}
        </div>
        {q.data && (
          <span className="board-office">
            {office && prose(office) + " · "}Участников — {total}
          </span>
        )}
      </div>
      <Loading query={q} />
      {q.data && !total && <section className="card">Пока нет участников</section>}
      {total > 0 && (
        <div className="board-layout">
          <section className="card board-main">
            <div
              className="podium"
              style={{ gridTemplateColumns: "repeat(" + podium.length + ", minmax(0,1fr))" }}
            >
              {podium.map((leader, i) => {
                const rank = leader.rank
                const first = rank === 1
                return (
                  <article key={i} className={first ? "podium-card first" : "podium-card"}>
                    <Avatar leader={leader} large />
                    <strong>
                      {leader.name}
                      {leader.is_me && " · Вы"}
                    </strong>

                    <div className={first ? "score first" : "score"} data-rank={rank}>
                      <b>{leader.attendance_percent}%</b>
                      <span>в офисе</span>
                      <em>
                        {coins(leader.coins_earned)} коинов · {leader.tasks_completed} заданий
                      </em>
                    </div>
                  </article>
                )
              })}
            </div>
            {rest.length > 0 && (
              <div className="board-table">
                <div className="board-head">
                  <span>Сотрудник</span>
                  <span>Офис, %</span>
                  <span>Коины</span>
                  <span>Задания</span>
                </div>
                <ol className="board-list">
                  {rest.map((leader, i) => {
                    const rank = leader.rank
                    const mine = leader.is_me
                    return (
                      <li key={i} className={mine ? "me" : ""}>
                        <span className="rank">{rank}</span>
                        <Avatar leader={leader} />
                        <span className="who">
                          <strong>
                            {leader.name}
                            {mine ? <em>Это вы</em> : null}
                          </strong>
                        </span>
                        <b>{leader.attendance_percent}%</b>
                        <span>{coins(leader.coins_earned)}</span>
                        <span>{leader.tasks_completed}</span>
                      </li>
                    )
                  })}
                </ol>
              </div>
            )}
          </section>
          <aside className="board-side">
            <section className="place-card">
              <span>Ваше место</span>
              <strong>
                {place ? (
                  <>
                    {place} <small>из {total}</small>
                  </>
                ) : (
                  "—"
                )}
              </strong>
              <p>Место зависит от посещаемости за выбранный период.</p>
            </section>
            <section className="card how-card">
              <h2>Как считается рейтинг</h2>
              <p>
                Места определяются по проценту посещаемости офиса за выбранный период: от большего к меньшему.
              </p>
              <p>При одинаковом проценте посещаемости сотрудники могут занимать одно место.</p>
            </section>
          </aside>
        </div>
      )}
    </div>
  )
}
