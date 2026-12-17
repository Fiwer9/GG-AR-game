import { useRef, useState } from "react"
import { Link, NavLink } from "react-router-dom"
import { cosmetics, formatCoins, profileStats, user, type Cosmetic } from "../data/mock"
import { SectionHead } from "./ShopPage"
import { Avatar } from "../components/Layout"
import {

  IconBook,
  IconCamera,
  IconCap,
  IconCheck,
  IconCoffee,
  IconCoin,
  IconGlasses,
  IconHeadphones,
  IconLock,
  IconPalette,
  IconShirt,
  IconStar,
} from "../icons"
import { useAppState } from "../context"

const itemIcons = {
  cap: IconCap,
  glasses: IconGlasses,
  headphones: IconHeadphones,
  palette: IconPalette,
  star: IconStar,
  shirt: IconShirt,
  coffee: IconCoffee,
  book: IconBook,
}

export function ProfilePage({ tab }: { tab: "purchases" | "customize" }) {
  const { photoUrl, setPhotoUrl, equippedId, equip, balance, purchases, ownedIds } = useAppState()
  const [period, setPeriod] = useState(0)
  const [photoOpen, setPhotoOpen] = useState(false)

  return (
    <div className="page profile-page">
      <SectionHead title="Профиль" subtitle="Личная информация, баланс и награды" />

      <div className="profile-hero">
        <section className="card identity" style={equippedId === "dawn" ? {backgroundImage: "url(/shop/sunrise.png)", backgroundSize:"cover"} : undefined}>
          <button type="button" className="avatar-wrap" aria-label="Изменить фото" onClick={() => setPhotoOpen(true)}>
            <Avatar photoUrl={photoUrl ?? (tab === "customize" || equippedId !== "cat" ? "/design/" + (equippedId === "second" ? "second" : "cat") + ".png" : null)} size="lg" />
            {equippedId === "frame" && <img className="avatar-frame" src="/design/frame.png" alt="" />}
            <span className="avatar-cam">
              <IconCamera />
            </span>
          </button>
          <div>
            <h2>{user.fullName}</h2>
            <p>
              {user.role} · {user.division}
            </p>
            <p>{user.office}</p>
          </div>

          <Link className="btn btn-ghost edit-look" to="/my-avatar"><IconPalette /> Изменить аватар</Link>
        </section>
        <section className="balance-card">
          <span>Доступный баланс</span>
          <strong>
            <IconCoin /> {formatCoins(balance)}
          </strong>
          <em>Альфа-коинов · {user.coinsUpdated}</em>
          <Link className="history-link" to="/activity">→ История операций</Link>
        </section>
      </div>

      <section className="card inventory">
        <h2>Инвентарь</h2>
        <div className="tabs" role="tablist">
          <NavLink to="/profile" end className={({ isActive }) => (isActive ? "tab-btn active" : "tab-btn")} role="tab" aria-selected={tab === "purchases"}>
            Мои призы · {purchases.length}
          </NavLink>
          <NavLink
            to="/profile-customization"
            className={({ isActive }) => (isActive ? "tab-btn active" : "tab-btn")}
            role="tab" aria-selected={tab === "customize"}
          >
            Кастомизация · {cosmetics.length - 1}
          </NavLink>
        </div>

        {tab === "purchases" ? (
          <div className="purchase-list">
            {purchases.map((item) => {
              const Icon = itemIcons[item.icon]
              return (
                <article key={item.id} className="purchase">
                  {["hoodie","mug","tickets","book"].includes(item.id)
                    ? <img src={"/design/" + item.id + ".png"} alt="" />
                    : <span className={`swatch ${item.tone}`}><Icon /></span>}
                  <div>
                    <strong>{item.title}</strong>
                    <p>{item.received}</p>
                  </div>
                  <em>{item.source}</em>
                </article>
              )
            })}
          </div>
        ) : (
          <div className="cosmetic-grid">

            {cosmetics.map((item) => (
              <CosmeticCard
                key={item.id}
                item={item}
                equipped={item.id === equippedId}
                owned={ownedIds.includes(item.id)}
                onEquip={() => equip(item.id)}
              />
            ))}
          </div>
        )}
      </section>

      <section className="card stats">
        <header className="card-head split">
          <h2>Статистика</h2>
          <div className="period-switch" role="group" aria-label="Период статистики">
            {["Неделя", "Месяц", "Всё время"].map((label, index) => (
              <button key={label} type="button" aria-pressed={period === index}
                className={period === index ? "on" : ""} onClick={() => setPeriod(index)}>
                {label}
              </button>
            ))}
          </div>
        </header>
        <div className="stat-grid">
          {profileStats.map((item) => (
            <article key={item.label}>
              <span>{item.label}</span>
              <strong>
                {item.coin ? <IconCoin /> : null}
                {item.values[period]}
              </strong>
            </article>
          ))}
        </div>
      </section>

      {photoOpen ? (
        <PhotoDialog
          photoUrl={photoUrl}
          onClose={() => setPhotoOpen(false)}
          onSave={setPhotoUrl}
        />
      ) : null}
    </div>
  )
}

function CosmeticCard({
  item,
  equipped,
  owned,
  onEquip,
}: {
  item: Cosmetic
  equipped: boolean
  owned: boolean
  onEquip: () => void
}) {
  return (
    <article className={equipped ? "cosmetic selected" : "cosmetic"}>
      <img src={"/design/" + item.id + ".png"} alt="" />
      <strong>{item.title}</strong>
      {owned ? (
        equipped ? (
          <button className="btn btn-soft" type="button" disabled>
            <IconCheck /> Применено
          </button>
        ) : (
          <button className="btn btn-red" type="button" onClick={onEquip}>
            Применить
          </button>
        )
      ) : (
        <Link className="btn btn-muted" to="/shop">
          <IconLock /> В магазине
        </Link>
      )}
    </article>
  )
}

function PhotoDialog({
  photoUrl,
  onClose,
  onSave,
}: {
  photoUrl: string | null
  onClose: () => void
  onSave: (url: string | null) => void
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<string | null>(photoUrl)
  const [error, setError] = useState("")

  function onFile(file: File | undefined) {
    if (!file) return
    if (!file.type.startsWith("image/")) {
      setError("Нужен файл изображения.")
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      setDraft(typeof reader.result === "string" ? reader.result : null)
      setError("")
    }
    reader.readAsDataURL(file)
  }

  return (
    <div className="modal-back" role="presentation" onMouseDown={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="photo-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <h2 id="photo-title">Изменить фото</h2>
        <p>Сейчас фото хранится только в браузере. Позже его будет отдавать бэкенд.</p>
        <button className="avatar avatar-lg preview" type="button" onClick={() => inputRef.current?.click()}>
          {draft ? <img src={draft} alt="" /> : user.initials}
        </button>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          hidden
          onChange={(event) => onFile(event.target.files?.[0])}
        />
        {error ? <p className="form-error">{error}</p> : null}
        <div className="modal-actions">
          <button className="btn btn-ghost" type="button" onClick={() => inputRef.current?.click()}>
            Выбрать файл
          </button>
          <button
            className="btn btn-ghost"
            type="button"
            onClick={() => {
              setDraft(null)
              setError("")
            }}
          >
            Сбросить
          </button>
          <button
            className="btn btn-red"
            type="button"
            onClick={() => {
              onSave(draft)
              onClose()
            }}
          >
            Сохранить
          </button>
        </div>
        <button className="modal-close" type="button" onClick={onClose}>
          Закрыть
        </button>
      </div>
    </div>
  )
}
