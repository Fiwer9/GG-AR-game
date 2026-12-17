import { Link, useParams } from "react-router-dom"
import { formatCoins, homeInOffice, homeAway, homeLeft } from "../data/mock"
import { useAppState } from "../context"
import { SectionHead } from "./ShopPage"

export function ActivityPage({ notifications = false }: { notifications?: boolean }) {
  const { transactions, office } = useAppState()
  const home = office === "in" ? homeInOffice : office === "away" ? homeAway : homeLeft
  return (
    <div className="page">
      <SectionHead title={notifications ? "Уведомления" : "Моя активность"} subtitle="За текущую сессию" />
      {!notifications && <section className="card stats">
        <h2>Сегодня</h2>
        <div className="stat-grid">
          {home.activity.map(item => <article key={item.id}><span>{item.label}</span><strong>{item.value}</strong></article>)}
        </div>
      </section>}
      <section className="card ledger">
        <h2>{notifications ? "События" : "История операций"}</h2>
        {transactions.length === 0 && <p>{notifications ? "Новых уведомлений нет" : "Здесь появятся начисления и покупки"}</p>}
        {transactions.map(({ title, amount }, index) => (
          <p key={transactions.length - index}>{title}<strong>{amount > 0 ? "+" : ""}{formatCoins(amount)}</strong></p>
        ))}
      </section>
    </div>
  )
}

export function ScanPage() {
  const { pointId } = useParams()
  const point = homeInOffice.points.find((item) => item.id === pointId)

  return (
    <div className="page">
      <section className="card stub scan">
        <p className="eyebrow">Сканирование QR</p>
        <h1>{point ? point.title : "Точка не найдена"}</h1>
        <p>
          {point
            ? `${point.place}. Награда +${point.reward} коинов. Камера и проверка кода появятся вместе с бэкендом.`
            : "Такой игровой точки нет в текущих данных."}
        </p>
        <div className="qr-frame" aria-hidden="true">
          <span />
        </div>
        <div className="stub-actions">
          <Link className="btn btn-ghost" to="/">
            Закрыть
          </Link>
          <Link className="btn btn-red" to="/ar-question">
            Обычный вопрос
          </Link>
          <Link className="btn btn-ghost" to="/ar-blitz">
            Блиц
          </Link>
          <Link className="btn btn-ghost" to="/ar-special">
            Особый
          </Link>
          <Link className="btn btn-ghost" to="/ar-route">
            Маршрут
          </Link>
        </div>
      </section>
    </div>
  )
}
