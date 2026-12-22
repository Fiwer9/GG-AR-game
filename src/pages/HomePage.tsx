import { prose } from "../typography"
import { useContext, useEffect } from "react"
import { NoticeContext } from "../components/noticeContext"
import { Goal } from "../components/Goal"
import { Link } from "react-router-dom"
import { cache, feature, currentVisit, useVisit, useMe, useData, coins, date, type S } from "../api/client"
import { Head, Loading } from "../components/Layout"
import {
  IconCoffee,
  IconBook,
  IconHeadphones,
  IconDrop,
  IconTarget,
  IconLock,
  IconQr,
  IconPin,
  IconCalendar,
  IconCheck,
  IconCoin,
} from "../icons"
type Point = S["DailyPointView"]
const statuses: Record<string, string> = {
  assigned: "Доступна",
  in_progress: "В процессе",
  available: "Доступна",
  unavailable: "Недоступна",
  completed: "Выполнено сегодня",
  failed: "Не выполнено",
  expired: "Срок истёк",
  next_step: "Следующий этап",
}
function PointRow({ p, open, title }: { p: Point; open: boolean; title?: string }) {
  const done = p.status === "completed"
  const finished = done || p.status === "failed" || p.status === "expired"
  const resume = p.assignment_id && p.status === "in_progress"
  const active = !finished && open && p.status !== "requires_check_in"
  const state = done ? "done" : active ? "ready" : "closed"
  const label = finished
    ? statuses[p.status]
    : !active
      ? "Нужен вход в офис"
      : p.available
        ? statuses[p.status] || "Доступна"
        : "Сканируйте QR"
  const [kind, Icon] = /кофе|кухн|coffee/i.test(p.name)
    ? (["coffee", IconCoffee] as const)
    : /библиот|книг/i.test(p.name)
      ? (["library", IconBook] as const)
      : /отдых|лаунж/i.test(p.name)
        ? (["lounge", IconHeadphones] as const)
        : /спорт|зал/i.test(p.name)
          ? (["gym", IconDrop] as const)
          : /переговор/i.test(p.name)
            ? (["library", IconTarget] as const)
            : (["coffee", IconPin] as const)
  const floor = p.floor && /^-?\d+$/.test(p.floor) ? p.floor + " этаж" : p.floor
  const location = [floor, p.zone_name].filter(Boolean).join(" · ") || p.location
  return (
    <li className={"point point-" + kind + " point-" + state}>
      <span className="point-icon" aria-hidden="true">
        <Icon />
      </span>
      <div className="point-copy">
        <div className="point-title">
          <strong>{prose(p.name)}</strong>
          <em>{label}</em>
        </div>
        {location && (
          <p>
            <IconPin />
            {location}
          </p>
        )}
        {title && <small>{title}</small>}
      </div>
      {finished && p.assignment_id ? (
        <Link className="btn point-result" title="Открыть результат" to={"/ar/" + p.assignment_id}>
          {done && <IconCheck />}
          {done ? "Выполнено" : "Результат"}
        </Link>
      ) : active ? (
        <Link className="btn btn-red" to={resume ? "/ar/" + p.assignment_id : "/scan/" + p.id}>
          {resume ? "Продолжить" : p.available ? "Можно выполнить" : "Сканировать QR"}
        </Link>
      ) : (
        <button className="btn btn-muted" disabled>
          <IconLock />
          Недоступно
        </button>
      )}
    </li>
  )
}
export function HomePage() {
  const openNotices = useContext(NoticeContext)
  const me = useMe().data!,
    visit = useVisit(),
    v = currentVisit(visit.data?.items[0]),
    open = v?.status === "open"
  const points = useData<Point[]>("/game-points"),
    today = useData<S["GameTodayResponse"] & { attendance_percent?: number }>("/game/today")
  const prefs = useData<S["Preferences"]>("/me/reminders")
  const day = today.data
  const canPlay = day?.requires_check_in == null ? open : !day.requires_check_in
  useEffect(() => {
    if (!day?.resets_at) return
    const delay = Date.parse(day.resets_at) - Date.now()
    if (!(delay > 0)) return
    const timer = setTimeout(() => {
      void cache.invalidateQueries({ queryKey: ["/game/today"] })
      void cache.invalidateQueries({ queryKey: ["/game-points"] })
    }, delay + 250)
    return () => clearTimeout(timer)
  }, [day?.resets_at])
  const routes = day?.assignments.filter(
    (a) =>
      a.route?.next_point &&
      (a.status === "in_progress" || a.route.completed_steps > 0) &&
      a.status !== "completed" &&
      a.status !== "expired" &&
      (!a.expires_at || Date.parse(a.expires_at) > today.dataUpdatedAt),
  )

  return (
    <div className="page home-page">
      <Head
        title="Главная"
        subtitle={
          day &&
          new Date(day.date + "T12:00:00").toLocaleDateString("ru-RU", {
            weekday: "long",
            day: "numeric",
            month: "long",
          })
        }
      />
      <div className="home-top">
        <section className="hero">
          <div>
            С возвращением,<h2>{me.first_name}!</h2>
          </div>
          <Link className="hero-qr" to="/scan">
            <IconQr />
            Сканировать QR
          </Link>
          <div className="hero-balance">
            Ваш баланс
            <strong>
              <IconCoin />
              {coins(me.wallet.balance)}
            </strong>
            <em>Альфа-коинов</em>
          </div>
        </section>
        <section className="visit">
          <header className="card-head split">
            <h2>Посещение офиса</h2>
            <Link to="/scan">Сканировать QR ›</Link>
          </header>
          <Loading query={visit} />
          {visit.data && (
            <div className="visit-body">
              <span className={open ? "visit-icon ok" : "visit-icon"}>
                {open ? <IconCheck /> : <IconCalendar />}
              </span>
              <div>
                <strong>
                  {open
                    ? "Вход зарегистрирован"
                    : v?.check_out_at
                      ? "Выход зарегистрирован"
                      : "Посещение не зарегистрировано"}
                </strong>
                {v && (
                  <p>
                    {v.office.name} · {open ? "Вход" : v.check_out_at ? "Последний выход" : "Последний вход"}{" "}
                    {date(v.check_out_at || v.check_in_at, v.office.timezone)}
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
      <div className="home-grid">
        <section className="card">
          <header className="card-head">
            <h2>Игровые точки {points.data && <small>· {points.data.length} в офисе</small>}</h2>
          </header>
          {canPlay &&
            routes?.map((a) => (
              <Link key={a.id} className="resume-route" to={"/ar/" + a.id}>
                <span>
                  <strong>{prose(a.task.title)}</strong>
                  <small>
                    Этап {a.route!.completed_steps + 1} из {a.route!.total_steps} ·{" "}
                    {a.route!.next_point?.name}
                  </small>
                </span>
                <b>Продолжить маршрут ›</b>
              </Link>
            ))}
          <Loading query={points} />
          {day && day.missing_slots > 0 && (
            <p role="status">
              На сегодня назначено заданий — {day.assignments.length} из 4. Сообщите администратору офиса.
            </p>
          )}
          {points.data?.length === 0 && <p>Нет активных точек</p>}
          <ul className="points">
            {points.data?.map((p) => (
              <PointRow
                key={p.id}
                p={p}
                open={canPlay}
                title={prose(day?.assignments.find((a) => a.id === p.assignment_id)?.task.title)}
              />
            ))}
          </ul>
        </section>
        <aside className="side-stack">
          {feature("goal") && <Goal />}
          <section className="card">
            <header className="card-head split">
              <h2>Моя активность</h2>
              <Link to="/activity">Подробнее ›</Link>
            </header>
            <Loading query={today} />
            {day && (
              <div className="rows">
                <p>
                  Завершено сегодня <b>{day.assignments.filter((a) => a.status === "completed").length}</b>
                </p>
                <p>
                  Заработано за игру <b>+{day.game_coins_earned_today}</b>
                </p>
                <p>
                  Осталось до лимита <b>{day.daily_limit_remaining}</b>
                </p>
                {day.attendance_percent != null && (
                  <p>
                    Посещаемость за неделю <b>{day.attendance_percent}%</b>
                  </p>
                )}
              </div>
            )}
          </section>
          <section className="card">
            <header className="card-head split">
              <h2>Напоминания</h2>
              <button className="notice-link" onClick={() => openNotices(true)}>
                Настроить ›
              </button>
            </header>
            <Loading query={prefs} />
            {prefs.data &&
              (prefs.data.enabled
                ? "Включены · " + prefs.data.start + " — " + prefs.data.end
                : "Включите напоминания, чтобы отмечать вход и выход вовремя.")}
          </section>
        </aside>
      </div>
    </div>
  )
}
