import { prose } from "../typography"
import { useContext } from "react"
import { NoticeContext } from "../components/noticeContext"
import { backdropClick } from "../components/backdrop"
import { feature, base } from "../api/client"
import { Character } from "../components/Character"
import type { Look } from "../character"
import { useLocation, useNavigate } from "react-router-dom"
import { PushSettings } from "../components/PushSettings"
import { useRef, useState, useEffect } from "react"
import { Link, NavLink } from "react-router-dom"
import { Head, Avatar, Loading, LogoutButton } from "../components/Layout"
import { useVisit, useMe, useData, useAction, api, coins, date, type S } from "../api/client"
import { IconPhotoEdit, IconCoin, IconBag, IconTrophy } from "../icons"
type Notice = { id: number; kind: string; created_at: string }
type Attendance = {
  weeks: { week_start: string; status: string; charged: number; refunded_at: string | null }[]
}
export function ProfilePage({ customize = false }: { customize?: boolean }) {
  const openNotices = useContext(NoticeContext)
  const [period, choosePeriod] = useState("all")
  const m = useMe().data!,
    stats = useData<S["StatisticsResponse"] & { attendance_percent?: number }>(
      "/me/statistics" + (feature("statistics") && period !== "all" ? "?period=" + period : ""),
    ),
    s = stats.data
  const items = useData<S["InventoryItemResponse"][]>("/me/inventory")
  const visit = useVisit().data?.items.find((i) => i.office.id === m.office_id)
  const nav = useNavigate(),
    welcome = useLocation().state?.welcome
  const latestBonus = s?.milestone_rewards?.reduce<S["MilestoneRewardView"] | undefined>(
    (last, item) => (!last || Date.parse(item.awarded_at) > Date.parse(last.awarded_at) ? item : last),
    undefined,
  )
  const visible = items.data?.filter(
    (i) => !customize || !/мерч|merch|physical|привилег/i.test(i.category || ""),
  )
  const equip = useAction((i: S["InventoryItemResponse"]) =>
    api("/me/inventory/" + i.id, "PATCH", { is_equipped: !i.is_equipped }),
  )
  return (
    <div className="page profile-page">
      <Head title="Профиль" subtitle="Личная информация, баланс и награды" />
      {welcome && (
        <div className="notice-strip" role="status">
          Аватар выбран! Вы можете его поменять в разделе Профиль.
          <button aria-label="Закрыть" onClick={() => nav("/profile", { replace: true })}>
            ×
          </button>
        </div>
      )}
      <div className="profile-hero">
        <section className="card identity">
          <div className="profile-picture">
            <Avatar />
            {feature("photo") && <ProfilePhoto />}
          </div>
          <div>
            <div className="profile-name">
              <h2>{m.full_name}</h2>
              <LogoutButton />
            </div>
            <p>{prose(m.department?.name)}</p>
            <p>{m.email}</p>

            <p>{(m as typeof m & { office_name?: string }).office_name || visit?.office.name}</p>
          </div>
          <div className="edit-look modal-actions">
            {["admin", "manager"].includes(m.role) && (
              <Link className="btn btn-ghost" to="/admin">
                {m.role === "admin" ? "Администрирование" : "Отчёты команды"}
              </Link>
            )}

            {feature("ranking") && (
              <Link className="btn btn-ghost" to="/leaderboard">
                <IconTrophy aria-hidden="true" width={18} height={18} />
                Рейтинг
              </Link>
            )}
            <button className="btn btn-ghost" onClick={() => openNotices(true)}>
              Напоминания
            </button>
          </div>
        </section>
        <section className="balance-card">
          Доступный баланс
          <strong>
            <IconCoin />
            {coins(m.wallet.balance)}
          </strong>
          Альфа-коинов
          <Link className="history-link" to="/activity">
            → История операций
          </Link>
        </section>
      </div>
      <section className="card player-card">
        <Character look={m.ar_avatar as Look} />
        <div>
          <h2>AR-аватар</h2>
          <p>Этот персонаж появляется в игровых заданиях. Его одежду и внешность можно менять бесплатно.</p>
          <Link className="btn btn-ghost" to="/my-avatar">
            Изменить аватар
          </Link>
        </div>
      </section>
      <section className="card inventory">
        <h2>Инвентарь</h2>
        <div className="tabs">
          <NavLink className="tab-btn" to="/profile" end>
            Мои покупки
          </NavLink>
          <NavLink className="tab-btn" to="/profile-customization">
            Кастомизация
          </NavLink>
        </div>
        <Loading query={items} />
        {visible?.length === 0 && <p>Здесь появятся ваши предметы</p>}
        {equip.error && <p role="alert">{equip.error.message}</p>}
        <div className={customize ? "cosmetic-grid" : "purchase-list"}>
          {visible?.map((i) => (
            <article
              key={i.id}
              className={customize ? "cosmetic " + (i.is_equipped ? "selected" : "") : "purchase"}
            >
              {i.image_url ? <img loading="lazy" src={i.image_url} alt="" /> : <IconBag />}
              <div>
                <strong>{prose(i.name)}</strong>
                <p>{customize ? prose(i.description) : date(i.acquired_at)}</p>
              </div>
              {customize ? (
                <button className="btn btn-red" disabled={equip.isPending} onClick={() => equip.mutate(i)}>
                  {i.is_equipped ? "Снять" : "Применить"}
                </button>
              ) : (
                <em>{i.is_equipped ? "Применено" : i.category}</em>
              )}
            </article>
          ))}
        </div>
      </section>
      <section className="card stats">
        <h2>{feature("statistics") ? "Статистика" : "Статистика за всё время"}</h2>
        {feature("statistics") && (
          <select
            className="period-picker"
            aria-label="Период статистики"
            value={period}
            onChange={(e) => choosePeriod(e.target.value)}
          >
            <option value="all">Всё время</option>
            <option value="week">Неделя</option>
            <option value="month">Месяц</option>
          </select>
        )}
        {s?.attendance_percent != null && <p>Посещаемость офиса · {s.attendance_percent}%</p>}
        <Loading query={stats} />
        {period === "all" && s && (
          <div className="bonus-progress">
            <strong>Дней участия: {s.participation_days}</strong>
            {latestBonus && (
              <small>
                Последний бонус за {latestBonus.required_days} дн. · +{latestBonus.reward_coins}
              </small>
            )}
          </div>
        )}
        {s && (
          <div className="stat-grid">
            {Object.entries({
              "Всего заработано": s.coins_earned_total,
              "Всего потрачено": s.coins_spent_total,
              "Предметов получено": s.items_purchased,
              "Оплаченных покупок": s.paid_purchases,
              "Пропущено недель": s.missed_weeks,
              Заданий: s.tasks_completed,
              Посещений: s.office_visits,
              "Дней участия": s.participation_days,
              "Часов в офисе": Math.round(s.office_time_seconds / 360) / 10,
              Вращений: s.fortune_wheel_spins,
              "Потрачено на колесо": s.fortune_wheel_coins_spent,
              Выиграно: s.fortune_wheel_coins_won,
              Штрафы: s.penalty_coins,
              Возвращено: s.refunded_coins,
            }).map(([label, value]) => (
              <article key={label}>
                <span>{label}</span>
                <strong>{value == null ? "—" : coins(value)}</strong>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
function ProfilePhoto() {
  const modal = useRef<HTMLDialogElement>(null)
  const upload = useAction(async (file: File | null) => {
    let photo = ""
    if (file) {
      if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 1024 * 1024)
        throw Error("Выберите JPG, PNG или WebP до 1 МБ.")
      photo = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onerror = () => reject(Error("Ошибка чтения"))
        reader.onload = () => resolve(String(reader.result))
        reader.readAsDataURL(file)
      })
      const image = new Image()
      image.src = photo
      await image.decode()
    }
    return api("/me/photo", photo ? "PUT" : "DELETE", photo ? { photo } : undefined)
  })
  const has = useMe().data?.avatar_url
  return (
    <>
      <button
        className="photo-trigger"
        aria-label="Изменить фото профиля"
        title="Изменить фото профиля"
        onClick={() => {
          upload.reset()
          modal.current?.showModal()
        }}
      >
        <IconPhotoEdit width={18} height={18} />
      </button>
      <dialog
        onClick={upload.isPending ? undefined : backdropClick()}
        className="photo-dialog"
        ref={modal}
        aria-label="Фотография профиля"
      >
        <h2>Фотография профиля</h2>
        <p>JPG, PNG, WebP до 1 МБ</p>
        <input
          aria-label="Выбрать фотографию"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          disabled={upload.isPending}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) upload.mutate(file, { onSuccess: () => modal.current?.close() })
            e.target.value = ""
          }}
        />
        {has && (
          <button
            disabled={upload.isPending}
            className="btn"
            onClick={() => upload.mutate(null, { onSuccess: () => modal.current?.close() })}
          >
            Удалить фото
          </button>
        )}
        {upload.error && <p role="alert">{upload.error.message}</p>}
        <button className="btn btn-ghost" onClick={() => modal.current?.close()}>
          Закрыть
        </button>
      </dialog>
    </>
  )
}
type Page<T> = { items: T[]; total: number }
const labels: Record<string, string> = {
  open: "Не закрыто",
  closed: "Завершено",
  missing_exit: "Выход не зарегистрирован",
  corrected: "Исправлено",
  present: "Посещение",
  excused: "Согласованное отсутствие",
  missed: "Пропуск",
  refunded: "Возврат",
  completed: "Завершено",
  failed: "Не выполнено",
  expired: "Срок истёк",
  assigned: "Назначено",
  in_progress: "В процессе",
}
function HistoryList({ kind }: { kind: string }) {
  const [offset, set] = useState(0)
  const zone = useVisit().data?.items[0]?.office.timezone
  const result = useData<
    Page<S["CoinTransactionResponse"] | S["OfficeVisitResponse"] | S["GameActivityItem"]>
  >("/me/" + kind + "?limit=20&offset=" + offset)
  return (
    <>
      <Loading query={result} />
      {result.data && !result.data.total && <p>Записей пока нет</p>}
      {result.data?.items.map((i) => {
        if ("reason" in i)
          return (
            <p key={i.id} className="coin-entry">
              <span>
                {prose(i.reason)}
                <br />
                {date(i.created_at, zone)} ·{" "}
                {(
                  { earn: "Начисление", spend: "Списание", penalty: "Штраф", refund: "Возврат" } as Record<
                    string,
                    string
                  >
                )[i.transaction_type] || i.transaction_type}
              </span>
              <b>
                {i.amount > 0 ? "+" : ""}
                {coins(i.amount)}
              </b>
            </p>
          )
        if ("office" in i)
          return (
            <p key={i.id} className="visit-entry">
              <span>
                {i.office.name}
                <br />
                {date(i.check_in_at, i.office.timezone)}{" "}
                {i.check_out_at && " — " + date(i.check_out_at, i.office.timezone)}
                {i.duration_seconds != null &&
                  i.status !== "missing_exit" &&
                  " · " + Math.floor(i.duration_seconds / 60) + " мин"}
              </span>
              <b>{labels[i.status] || i.status}</b>
            </p>
          )
        return (
          <p key={i.assignment_id} className="coin-entry">
            <span>
              {i.task_title} · {labels[i.status] || i.status}
              <br />
              {date(i.assigned_at, zone)}
            </span>
            <b>+{coins(i.coins_awarded)}</b>
          </p>
        )
      })}
      {offset > 0 && (
        <button className="btn" onClick={() => set(offset - 20)}>
          Назад
        </button>
      )}{" "}
      {result.data && offset + 20 < result.data.total && (
        <button className="btn" onClick={() => set(offset + 20)}>
          Далее
        </button>
      )}
    </>
  )
}
function Weeks() {
  const q = useData<Attendance>("/me/attendance")
  return (
    <>
      <Loading query={q} />
      {q.data?.weeks.length === 0 && <p>Записей пока нет</p>}
      {q.data?.weeks.map((w) => (
        <p key={w.week_start} className="coin-entry">
          <span>{w.week_start} · {labels[w.status] || w.status}</span>
          <b>
            {w.refunded_at ? "Возврат " : "Списано "}
            {w.charged}
          </b>
        </p>
      ))}
    </>
  )
}
export function History() {
  const [kind, set] = useState("coin-transactions")
  return (
    <div className="page">
      <Head title="Моя активность" />
      <section className="card ledger">
        <div className="tabs">
          {Object.entries({
            "coin-transactions": "Коины",
            "office-visits": "Посещения",
            "game-activity": "Задания",
            attendance: "Недели",
          }).map(([id, title]) => (
            <button
              key={id}
              aria-pressed={kind === id}
              className={"tab-btn " + (kind === id ? "active" : "")}
              onClick={() => set(id)}
            >
              {title}
            </button>
          ))}
        </div>
        {kind === "attendance" ? <Weeks /> : <HistoryList key={kind} kind={kind} />}
      </section>
    </div>
  )
}
export function Notifications({ reminders, close }: { reminders: boolean; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const [settings, tab] = useState(reminders)
  const slot = "gg.notices:" + base + ":" + useMe().data!.id
  const [history, remember] = useState<Notice[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(slot) || "[]")
    } catch {
      return []
    }
  })
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])

  const list = useData<Notice[]>("/me/notifications"),
    prefs = useData<S["Preferences"]>("/me/reminders")
  const read = useAction(async (n: Notice) => {
    await api("/me/notifications/" + n.id + "/read", "POST")
    const next = [n, ...history.filter((item) => item.id !== n.id)]
    remember(next)
    try {
      sessionStorage.setItem(slot, JSON.stringify(next))
    } catch {
      /* In-memory history remains available. */
    }
  })
  const unread = list.data ?? []
  const messages = [...unread, ...history.filter((n) => !unread.some((u) => u.id === n.id))].sort(
    (a, b) => Date.parse(b.created_at) - Date.parse(a.created_at),
  )

  const update = useAction((data: FormData) =>
    api("/me/reminders", "PUT", {
      enabled: data.has("enabled"),
      start: data.get("start"),
      end: data.get("end"),
    }),
  )
  return (
    <dialog
      className="notice-panel"
      ref={ref}
      aria-label="Уведомления"
      onCancel={close}
      onClick={backdropClick(close)}
    >
      <header>
        <h2>Уведомления</h2>
        <button className="round-close" aria-label="Закрыть уведомления" onClick={close}>
          ×
        </button>
      </header>
      <div className="notice-tabs">
        <button aria-pressed={!settings} onClick={() => tab(false)}>
          Все{messages.length ? " · " + messages.length : ""}
        </button>
        <button aria-pressed={settings} onClick={() => tab(true)}>
          Напоминания
        </button>
      </div>
      <section hidden={!settings}>
        <Loading query={prefs} />
        {prefs.data && (
          <form
            className="reminder-form"
            onChange={() => update.reset()}
            onSubmit={(e) => {
              e.preventDefault()
              update.mutate(new FormData(e.currentTarget))
            }}
          >
            <label>
              <input type="checkbox" name="enabled" defaultChecked={prefs.data.enabled} /> Напоминать о входе
              и выходе
            </label>
            <label>
              Вход <input required type="time" name="start" defaultValue={prefs.data.start} />
            </label>
            <label>
              Выход <input required type="time" name="end" defaultValue={prefs.data.end} />
            </label>
            <button className="btn btn-red" disabled={update.isPending}>
              {update.isPending ? "Сохранение…" : update.isSuccess ? "Сохранено" : "Сохранить"}
            </button>
          </form>
        )}
        {update.error && <p role="alert">{update.error.message}</p>}
        <PushSettings />
      </section>
      <section hidden={settings}>
        <Loading query={list} />
        {read.error && <p role="alert">{read.error.message}</p>}
        {list.data && !messages.length && <p>Уведомлений пока нет</p>}
        {messages.map((n) => {
          const fresh = unread.some((u) => u.id === n.id)
          return (
            <article key={n.id} className="notice-message" data-unread={fresh}>
              <strong>
                {["entry", "check_in", "start"].includes(n.kind)
                  ? "Отметьте вход в офис"
                  : "Отметьте выход из офиса"}
              </strong>
              <div>
                <small>{date(n.created_at)}</small>
                {fresh ? (
                  <button className="notice-link" disabled={read.isPending} onClick={() => read.mutate(n)}>
                    Прочитано
                  </button>
                ) : (
                  <small>Прочитано</small>
                )}
              </div>
            </article>
          )
        })}
      </section>
    </dialog>
  )
}
