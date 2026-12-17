import { useEffect } from "react"
import { SectionHead } from "./ShopPage"
import { Link } from "react-router-dom"
import type { GamePoint, HomeSnapshot, OfficeStatus } from "../data/mock"
import { achievementOffers, formatCoins } from "../data/mock"
import { useAppState } from "../context"
import {
  IconBook,
  IconCalendar,
  IconCheck,
  IconCoffee,
  IconCoin,
  IconDrop,
  IconHeadphones,
  IconInfo,
  IconLock,
  IconPin,
  IconQr,
  IconTarget,
  IconTasks,
} from "../icons"

const pointIcons = {
  coffee: IconCoffee,
  library: IconBook,
  lounge: IconHeadphones,
  gym: IconDrop,
}

export function HomePage({ data, office }: { data: HomeSnapshot; office: OfficeStatus }) {
  const { balance, goal, setOffice } = useAppState()
  useEffect(() => {
    setOffice(office)
  }, [office, setOffice])

  const shownGoal = office !== "in" ? null : goal
  const parking = shownGoal?.title === "Парковочное место"
  const offer = achievementOffers.find(item => item.title === shownGoal?.title)
  const progress = offer ? Math.round(100 * offer.progress / offer.total) : shownGoal && shownGoal.price > 0 ? Math.min(100, Math.round((balance / shownGoal.price) * 100)) : 0

  return (
    <div className="page home-page">
      <SectionHead title="Главная" subtitle={data.dateLabel} />
      <div className="home-top">
        <section className="hero">
          <div>
            <p>{data.greeting}</p>
            <h2>{data.name}</h2>
          </div>
          <Link className="hero-qr" to="/scan/coffee"><IconQr />Сканировать QR</Link>
          <div className="hero-balance">
            <span>Ваш баланс</span>
            <strong>
              <IconCoin />
              {formatCoins(balance)}
            </strong>
            <em>Альфа-коинов</em>
          </div>
        </section>
        <section className={data.visit.ok ? "visit visit-ok" : "visit"}>
          <header className="card-head split">
            <h2>Посещение офиса</h2>
            <details className="visit-menu">
              <summary className={"status-" + office}>{office === "in" ? "● Отлично" : office === "away" ? "● Не отмечено" : "● Вне офиса"}</summary>
              <nav onClick={event => event.currentTarget.closest("details")?.removeAttribute("open")}>
                <Link to="/">В офисе</Link>
                <Link to="/main-not-in-office">Не в офисе</Link>
                <Link to="/main-leaved-office">Вышли из офиса</Link>
              </nav>
            </details>
          </header>
          <div className="visit-body">
            <span className={data.visit.ok ? "visit-icon ok" : "visit-icon"}>{data.visit.ok ? <IconCheck /> : <IconCalendar />}</span>
            <div><strong>{data.visit.title}</strong><p>{data.visit.when}</p></div>
          </div>
          <p className="visit-note">{!data.visit.ok && <IconInfo />}{data.visit.note}</p>
        </section>
      </div>

      <div className="home-grid">
        <section className="card">
          <header className="card-head">
            <h2>Игровые точки <small>· 4 в офисе</small></h2>
          </header>
          <ul className="points">
            {data.points.map((point) => (
              <PointRow key={point.id} point={point} />
            ))}
          </ul>
        </section>

        <div className="side-stack">
          <section className="card">
            <header className="card-head split">
              <h2>Моя цель</h2>
              {shownGoal ? (
                <Link to="/shop-achievements">Изменить ›</Link>
              ) : null}
            </header>
            {shownGoal ? (
              <div className="goal">
                <div className="goal-icon">
                  {parking ? <img src="/design/parking.png" alt="" /> : <IconHeadphones />}
                </div>
                <div>
                  <strong>{shownGoal.title}</strong>
                  <span>
                    <IconCoin /> {formatCoins(shownGoal.price)}
                  </span>
                </div>
                <div className="progress-meta">
                  <span>
                    {parking ? "Посетить офис: 37 из 60 раз" : offer?.condition ?? "Накоплено коинов"}
                  </span>
                  <span>{progress}%</span>
                </div>
                <div className="progress" aria-hidden="true">
                  <span style={{ width: `${progress}%` }} />
                </div>
                <p>
                  Накоплено {formatCoins(balance)} из {formatCoins(shownGoal.price)} Альфа-коинов
                </p>
              </div>
            ) : (
              <div className="goal goal-empty">
                <div className="goal-icon empty">
                  <IconTarget />
                </div>
                <strong>Цель ещё не выбрана</strong>
                <p>Выберите награду в магазине — мы покажем, сколько осталось накопить</p>
                <Link className="btn btn-red" to="/shop-achievements">
                  Выбрать награду
                </Link>
              </div>
            )}
          </section>

          <section className="card">
            <header className="card-head split">
              <h2>Моя активность</h2>
              <Link to="/activity">Подробнее ›</Link>
            </header>
            <ul className="activity">
              {data.activity.map((item) => (
                <li key={item.id}>
                  <span className={`activity-icon ${item.id}`}>
                    {item.id === "tasks" ? <IconTasks /> : null}
                    {item.id === "earned" ? <IconCoin /> : null}
                    {item.id === "days" ? <IconCalendar /> : null}
                  </span>
                  <span>{item.label}</span>
                  <strong>{item.value}</strong>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  )
}

function PointRow({ point }: { point: GamePoint }) {
  const Icon = pointIcons[point.id as keyof typeof pointIcons] ?? IconPin

  return (
    <li className={`point point-${point.status} point-${point.id}`}>
      <span className="point-icon">
        <Icon />
      </span>
      <div className="point-copy">
        <div className="point-title">
          <strong>{point.title}</strong>
          <em>{point.statusLabel}</em>
        </div>
        <p>
          <IconPin />
          {point.place}
        </p>
      </div>
      {point.status === "available" && <div className="quest">Текстовый квест <em>● Доступна</em></div>}
      {point.status === "available" ? (
        <Link className="btn btn-red" to={point.id === "coffee" ? "/ar-question" : `/scan/${point.id}`}>
          <span className="desktop-action">Можно выполнить</span><span className="phone-action"><IconQr />{point.id === "coffee" ? "Пройти AR-демо" : "Сканировать QR"}</span>
        </Link>
      ) : (
        <button className="btn btn-muted" type="button" disabled>
          {point.status === "done" ? <IconCheck /> : <IconLock />}
          {point.status === "done" ? "Выполнено" : "Недоступно"}
        </button>
      )}
    </li>
  )
}
