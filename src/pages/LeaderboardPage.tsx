import { useState } from "react"
import { formatCoins, leaderboardPeriods, user, type Leader } from "../data/mock"
import { SectionHead } from "./ShopPage"

const medals = { 1: "gold", 2: "silver", 3: "bronze" } as const

function Avatar({ leader, place, large }: { leader: Leader; place?: number; large?: boolean }) {
  const medal = place && place in medals ? medals[place as 1 | 2 | 3] : null
  return (
    <span className={large ? `lb-avatar lg tone-${leader.tone}` : `lb-avatar tone-${leader.tone}`}>
      {leader.initials}
      {medal ? <i className={`medal ${medal}`}>{place}</i> : null}
    </span>
  )
}

export function LeaderboardPage() {
  const [periodId, setPeriodId] = useState(leaderboardPeriods[0].id)
  const period = leaderboardPeriods.find((item) => item.id === periodId) ?? leaderboardPeriods[0]
  const podium = [period.leaders[1], period.leaders[0], period.leaders[2]]
  const rest = period.leaders.slice(3)
  const place = period.leaders.findIndex((leader) => leader.name === user.shortName) + 1

  return (
    <div className="page">
      <SectionHead title="Таблица лидеров" subtitle="Рейтинг посещаемости офиса" />
      <p className="board-office">Москва-Сити · {period.total} участников</p>
      <div className="period-switch" role="group" aria-label="Период рейтинга">
        {leaderboardPeriods.map((item) => (
          <button
            key={item.id} aria-pressed={item.id === periodId}
            className={item.id === periodId ? "on" : ""}
            type="button"
            onClick={() => setPeriodId(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div className="board-layout">
        <section className="card board-main">
          <div className="podium">
            {podium.map((leader) => {
              const rank = period.leaders.findIndex((item) => item.id === leader.id) + 1
              const first = rank === 1
              return (
                <article key={leader.id} className={first ? "podium-card first" : "podium-card"}>
                  <Avatar leader={leader} place={rank} large />
                  <strong>{leader.name}</strong>
                  <small>{leader.role}</small>
                  <div className={first ? "score first" : "score"}>
                    <b>{leader.percent}%</b>
                    <span>в офисе</span>
                    <em>
                      {formatCoins(leader.coins)} коинов · {leader.tasks} заданий
                    </em>
                  </div>
                </article>
              )
            })}
          </div>
          <div className="board-table">
            <div className="board-head">
              <span>Сотрудник</span>
              <span>Офис, %</span>
              <span>Коины</span>
              <span>Задания</span>
            </div>
            <ol className="board-list">
              {rest.map((leader) => {
                const rank = period.leaders.findIndex((item) => item.id === leader.id) + 1
                const mine = leader.name === user.shortName
                return (
                  <li key={leader.id} className={mine ? "me" : ""}>
                    <span className="rank">{rank}</span>
                    <Avatar leader={leader} />
                    <span className="who">
                      <strong>
                        {leader.name}
                        {mine ? <em>Это вы</em> : null}
                      </strong>
                      <small>{leader.role}</small>
                    </span>
                    <b>{leader.percent}%</b>
                    <span>{formatCoins(leader.coins)}</span>
                    <span>{leader.tasks}</span>
                  </li>
                )
              })}
            </ol>
          </div>
        </section>
        <aside className="board-side">

          <section className="place-card">
            <span>Ваше место</span>
            <strong>
              {place} <small>из {period.total}</small>
            </strong>
            <p>Место зависит от посещаемости за выбранный период.</p>
          </section>
          <section className="card how-card">
            <h2>Как считается рейтинг</h2>
            <p>
              Места определяются по проценту посещаемости офиса за выбранный период: от большего к меньшему.
            </p>
            <p>
              При равной посещаемости учитываются выполненные задания, затем количество заработанных Альфа-коинов.
            </p>
          </section>
        </aside>
      </div>
    </div>
  )
}
