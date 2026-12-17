import { useEffect, useMemo, useRef, useState } from "react"
import { Link, NavLink } from "react-router-dom"
import {
  achievementOffers,
  catalog,
  formatCoins,
  type AchievementOffer,
  type CatalogProduct,
  type Purchase,
} from "../data/mock"
import { IconTarget, IconBell, IconCoin, IconCoffee, IconCap, IconHeadphones, IconLock, IconPalette, IconShirt, IconStar } from "../icons"
import { useAppState } from "../context"

const icons = {
  shirt: IconShirt,
  star: IconStar,
  palette: IconPalette,
  headphones: IconHeadphones,
  coffee: IconCoffee,
  cap: IconCap,
}

export function ShopTabs({ current }: { current: "catalog" | "offers" | "wheel" }) {
  const tabBar = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const bar = tabBar.current
    if (!bar) return
    const active = bar.querySelector<HTMLElement>(".active")
    if (active) bar.scrollLeft = active.offsetLeft - (bar.clientWidth - active.offsetWidth) / 2
  }, [current])
  const tabs = [
    { id: "catalog", to: "/shop", label: "Каталог" },
    { id: "offers", to: "/shop-achievements", label: "Особые предложения" },
    { id: "wheel", to: "/shop-wheel", label: "Колесо фортуны" },
  ] as const
  return (
    <div ref={tabBar} className="segmented" role="tablist">
      {tabs.map((tab) => (
        <NavLink key={tab.id} to={tab.to} className={tab.id === current ? "segment active" : "segment"} role="tab" aria-selected={tab.id === current}>
          {tab.label}
        </NavLink>
      ))}
    </div>
  )
}

export function SectionHead({
  title,
  subtitle,
  displayBalance,
  away,
}: {
  title: string
  subtitle: string
  displayBalance?: number
  away?: boolean
}) {
  const { balance, office: currentOffice } = useAppState()
  const office = away ? "away" : currentOffice
  const officeLabel = office === "in" ? "В офисе" : office === "left" ? "Вышли из офиса" : "Не в офисе"
  return (
    <header className="profile-top">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      <div className="profile-tools">
        <span className={office === "in" ? "office-pill on" : "office-pill"}>
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path d="M2 17h16M4 17V3h8v14m0-10h4v10M6 6h4m-4 3h4m-4 3h4"/>
          </svg>{officeLabel}</span>
        {title !== "Профиль" && <span className="coin-pill">
          <IconCoin /> {formatCoins(displayBalance ?? balance)}
        </span>}
        <Link className="icon-btn" to="/notifications" aria-label="Уведомления">
          <IconBell />
        </Link>
      </div>
    </header>
  )
}

export function ShopPage({ mode }: { mode: "catalog" | "offers" }) {
  const { balance, buy, ownedIds } = useAppState()
  const [sort, setSort] = useState("default")
  const [category, setCategory] = useState("all")
  const [dialog, setDialog] = useState<null | { title: string; text: string; ok?: () => void }>(null)

  const products = useMemo(() => {
    const list = catalog.filter((item) => category === "all" || item.category === category)
    const copy = [...list]
    if (sort === "price") copy.sort((a, b) => a.price - b.price)
    if (sort === "name") copy.sort((a, b) => a.title.localeCompare(b.title, "ru"))
    if (sort === "available") {
      const unavailable = (item: CatalogProduct) => ownedIds.includes(item.id) || item.price > balance
      copy.sort((a, b) => Number(unavailable(a)) - Number(unavailable(b)))
    }
    return copy
  }, [balance, category, ownedIds, sort])

  const offers = achievementOffers.filter(item => category === "all" || item.tone === category)
  if (sort === "price") offers.sort((a,b) => a.price - b.price)
  if (sort === "name") offers.sort((a,b) => a.title.localeCompare(b.title,"ru"))
  if (sort === "available") offers.sort((a,b) => Number(b.progress >= b.total) - Number(a.progress >= a.total))

  function askBuy(item: { id: string; title: string; price: number; icon?: string; locked?: boolean }) {
    const icon: Purchase["icon"] =
      item.icon === "coffee" || item.icon === "star" || item.icon === "shirt" || item.icon === "book" ? item.icon : "shirt"
    if (ownedIds.includes(item.id)) {
      setDialog({ title: "Уже у вас", text: `«${item.title}» уже есть в инвентаре.` })
      return
    }
    if (item.locked) {
      setDialog({ title: "Награда закрыта", text: "Сначала выполните условие. После этого награду можно купить." })
      return
    }
    if (balance < item.price) {
      setDialog({
        title: "Не хватает коинов",
        text: `Нужно ${formatCoins(item.price)}, на балансе ${formatCoins(balance)}.`,
      })
      return
    }
    setDialog({
      title: "Подтвердить покупку",
      text: `Списать ${formatCoins(item.price)} Альфа-коинов за «${item.title}»?`,
      ok: () => {
        buy({ ...item, icon })
        setDialog({ title: "Покупка оформлена", text: "Награда появилась в профиле. Данные пока фиктивные." })
      },
    })
  }

  return (
    <div className="page shop-page">
      <SectionHead
        title="Магазин"
        subtitle="Обменивайте Альфа-коины на награды"
      />
      <ShopTabs current={mode === "catalog" ? "catalog" : "offers"} />
      <div className="shop-toolbar">
          <label>
            <select aria-label="Сортировка" value={sort} onChange={(event) => setSort(event.target.value)}>
              <option value="default">Все товары</option>
              <option value="available">Сначала доступные</option>
              <option value="price">Сначала дешевле</option>
              <option value="name">По названию</option>
            </select>
          </label>
          <label>
            <select aria-label="Категория" value={category} onChange={(event) => setCategory(event.target.value)}>
              <option value="all">Все категории</option>
              {mode === "catalog" ? <>
              <option value="avatar">Аватар</option>
              <option value="background">Фон и тема</option>
              <option value="badge">Значки</option>
              <option value="merch">Мерч</option>
              </> : achievementOffers.map(item => <option key={item.id} value={item.tone}>{item.title}</option>)}
            </select>
          </label>
        </div>
      {mode === "catalog" ? (
        <div className="product-grid">
          {products.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              owned={ownedIds.includes(product.id)}
              balance={balance}
              onBuy={() => askBuy(product)}
            />
          ))}
        </div>
      ) : (
        <div className="offer-grid">
          <p className="offer-note">ⓘ &nbsp; Награды открываются после выполнения условий. После открытия их можно купить за Альфа-коины.</p>
          {offers.map((offer) => (
            <OfferCard
              key={offer.id}
              offer={offer}
              owned={ownedIds.includes(offer.id)}
              onBuy={() => askBuy({ ...offer, locked: offer.progress < offer.total })}
            />
          ))}
        </div>
      )}
      {dialog ? (
        <div className="modal-back" role="presentation" onMouseDown={() => setDialog(null)}>
          <div className="modal" role="dialog" aria-modal="true" onMouseDown={(event) => event.stopPropagation()}>
            <h2>{dialog.title}</h2>
            <p>{dialog.text}</p>
            <div className="modal-actions">
              <button className="btn btn-ghost" type="button" onClick={() => setDialog(null)}>
                Закрыть
              </button>
              {dialog.ok ? (
                <button
                  className="btn btn-red"
                  type="button"
                  onClick={() => {
                    dialog.ok?.()
                  }}
                >
                  Подтвердить
                </button>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function ProductCard({
  product,
  owned,
  balance,
  onBuy,
}: {
  product: CatalogProduct
  owned: boolean
  balance: number
  onBuy: () => void
}) {
  const short = Math.max(0, product.price - balance)
  const canBuy = !owned && short === 0
  return (
    <article className="product-card">
      <img className="product-art" src={product.image} alt="" />
      <div className="product-copy">
        <strong>{product.title}</strong>
        <p>{product.description}</p>
      </div>
      <div className="product-price">
        <span>
          <IconCoin /> {formatCoins(product.price)}
        </span>
      </div>
      {owned ? null : (
        <p className={canBuy ? "product-status ok" : "product-status bad"}>
          {canBuy ? "✓ Хватает на покупку" : `Не хватает ${formatCoins(short)} коинов`}
        </p>
      )}
      <button className={canBuy ? "btn btn-red" : "btn btn-muted"} type="button" onClick={onBuy} disabled={!canBuy}>
        {owned ? "Куплено" : "Купить"}
      </button>
    </article>
  )
}

function OfferCard({ offer, owned, onBuy }: { offer: AchievementOffer; owned: boolean; onBuy: () => void }) {
  const { goal, setGoal, clearGoal, balance } = useAppState()
  const selected = goal?.title === offer.title
  const Icon = icons[offer.icon]
  const ready = offer.progress >= offer.total
  const percent = Math.min(100, Math.round((offer.progress / offer.total) * 100))
  return (
    <article className="offer-card">
      <button className="goal-toggle" type="button" aria-label={"Моя цель — " + offer.title} aria-pressed={selected}
        onClick={() => selected ? clearGoal() : setGoal({ title:offer.title, price:offer.price })}><IconTarget /></button>
      <div className="offer-top">
        <span className={"swatch offer-" + offer.tone}>
          <Icon />{!ready && <IconLock className="offer-lock" />}
        </span>
        <div>
          <strong>{offer.title}</strong>
          <p>{offer.description}</p>
        </div>
        <em className={ready ? "pill ok" : "pill"}>{owned ? "Куплено" : ready ? "Доступна" : "Заблокирована"}</em>
      </div>
      <div className="offer-progress">
        <span>{offer.condition}</span>
        <span>
          {offer.progress} / {offer.total}
        </span>
      </div>
      <div className="progress" aria-hidden="true">
        <span className={ready ? "ok" : ""} style={{ width: `${percent}%` }} />
      </div>
      <div className="offer-buy">
        <strong>
          <IconCoin /> {formatCoins(offer.price)}
        </strong>
        <button className={ready && !owned && balance >= offer.price ? "btn btn-red" : "btn btn-muted"} type="button" onClick={onBuy} disabled={!ready || owned || balance < offer.price}>
          {owned ? "Куплено" : "Купить"}
        </button>
      </div>
    </article>
  )
}
