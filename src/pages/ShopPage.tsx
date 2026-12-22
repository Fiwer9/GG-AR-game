import { prose } from "../typography"
import { backdropClick } from "../components/backdrop"
import { categoryName } from "../categories"
import { useState } from "react"
import { NavLink } from "react-router-dom"
import { Head, Loading } from "../components/Layout"
import { useGoal, type Item } from "../useGoal"
import { feature, coins, pay, useMe, useData, useAction, type S } from "../api/client"
import {
  IconCoin,
  IconBag,
  IconGlasses,
  IconCap,
  IconShirt,
  IconTarget,
  IconLock,
  IconStar,
  IconCoffee,
  IconInfo,
} from "../icons"

const artwork: [RegExp, string][] = [
  [/пульс|pulse/i, "pulse"],
  [/альфа.?лис|fox/i, "fox"],
  [/рассвет|sunrise/i, "sunrise"],
  [/мята|mint/i, "mint"],
  [/неон|neon/i, "neon"],
  [/премьера|star/i, "star"],
  [/стикер|эмоци|stickers/i, "stickers"],
  [/орбит|космос|orbit/i, "orbit"],
]

const categoryArt: Record<string, string> = {
  profile_background: "sunrise",
  avatar_frame: "pulse",
  profile_title: "star",
  effect_2d: "stickers",
  profile_theme: "neon",
  avatar: "fox",
  badge: "star",
}

function ProductArt({ item, rewards }: { item: Item; rewards: boolean }) {
  const [failed, setFailed] = useState<string[]>([])
  const remote = item.image_url?.trim()
  const art =
    !rewards &&
    (artwork.find(([pattern]) => pattern.test(item.name))?.[1] ??
      (/рамк/i.test(item.name) ? "pulse" : categoryArt[item.category ?? ""]))
  const local = art ? "/shop/" + art + ".png" : ""
  const src = remote && !failed.includes(remote) ? remote : local
  const Icon = /очки/i.test(item.name)
    ? IconGlasses
    : /кепк/i.test(item.name)
      ? IconCap
      : /футболк|худи/i.test(item.name)
        ? IconShirt
        : IconBag
  if (!src || failed.includes(src))
    return (
      <div className="product-art product-placeholder" aria-hidden="true">
        <Icon />
      </div>
    )
  return (
    <img
      loading="lazy"
      decoding="async"
      className="product-art"
      alt=""
      src={src}
      onError={() => setFailed((previous) => [...previous, src])}
    />
  )
}

function RewardDetails({ item, locked }: { item: Item; locked: boolean }) {
  const { name, condition, required = 0, progress, stock } = item
  const [tone, Icon] = /футбол|худи/i.test(name)
    ? (["shirt", IconShirt] as const)
    : /круж|кофе/i.test(name)
      ? (["mug", IconCoffee] as const)
      : /ужин|сертификат|подар/i.test(name)
        ? (["dinner", Gift] as const)
        : /значок|звезд/i.test(name)
          ? (["badge", IconStar] as const)
          : (["library", IconBag] as const)
  const [broken, setBroken] = useState("")
  const caption =
    condition || (item.metric === "participation_days" ? "Дней посещения офиса" : "Выполнено игровых заданий")
  return (
    <>
      <div className="merch-head">
        <span className={"merch-icon offer-" + tone}>
          {item.image_url && broken !== item.image_url ? (
            <img src={item.image_url} alt="" onError={() => setBroken(item.image_url!)} />
          ) : (
            <Icon width={36} height={36} strokeWidth={1.3} />
          )}
          {locked && (
            <span className="merch-lock">
              <IconLock width={16} height={16} />
            </span>
          )}
        </span>
        <div className="product-copy">
          <span className={"merch-state" + (locked || !stock || item.is_owned ? " muted" : "")}>
            {item.is_owned ? (
              "Куплено"
            ) : locked ? (
              <>
                <IconLock width={14} height={14} /> Заблокирована
              </>
            ) : !stock ? (
              "Нет в наличии"
            ) : (
              "● Доступна"
            )}
          </span>
          <strong>{prose(name)}</strong>
          <p>{prose(item.description)}</p>
        </div>
      </div>
      {required > 0 && (
        <div className="unlock">
          <div>
            <IconTarget width={22} height={22} />
            <span>{caption}</span>
            <b>
              {Math.min(progress ?? 0, required)} / {required}
            </b>
          </div>
          <div
            className="merch-track"
            role="progressbar"
            aria-label={caption}
            aria-valuenow={Math.min(progress ?? 0, required)}
            aria-valuemax={required}
          >
            <div
              style={{
                width: Math.min(100, ((progress ?? 0) * 100) / required) + "%",
                background: locked ? "var(--red)" : "var(--green)",
              }}
            />
          </div>
        </div>
      )}
    </>
  )
}
function Gift() {
  return (
    <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinejoin="round">
      <path d="M2 8h20v5H2zM4 13v9h16v-9M12 8v14M12 8C1 8 7-3 12 8c5-11 11 0 0 0Z" />
    </svg>
  )
}

export function ShopTabs() {
  return (
    <nav className="segmented">
      <NavLink className="segment" to="/shop" end>
        Каталог
      </NavLink>
      {feature("merch") && (
        <NavLink className="segment" to="/achievements">
          За достижения
        </NavLink>
      )}
      <NavLink className="segment" to="/shop-wheel">
        Колесо фортуны
      </NavLink>
    </nav>
  )
}
export function ShopPage({ rewards = false }: { rewards?: boolean }) {
  if (rewards && !feature("merch"))
    return (
      <div className="page shop-page">
        <Head title="Магазин" />
        <ShopTabs />
        <section className="card">
          <h2>Награды за достижения</h2>
          <p>Здесь появится мерч за выполнение заданий. Каталог пока недоступен.</p>
        </section>
      </div>
    )
  return <Catalog rewards={rewards} />
}
function Catalog({ rewards }: { rewards: boolean }) {
  const { goal, change, error, pending } = useGoal()
  const goalKey = (i: Item) => (rewards ? "reward:" : "item:") + i.id
  const me = useMe().data!,
    catalog = useData<Item[]>(rewards ? "/shop/achievements" : "/shop/items")
  const [selected, select] = useState<Item | null>(null),
    [category, filter] = useState(""),
    [sort, order] = useState("price")
  const purchase = useAction((item: Item) =>
    pay<S["PurchaseResponse"]>(me.id, "/shop/purchases", { shop_item_id: item.id }),
  )
  const current = catalog.data?.find((i) => i.id === selected?.id)
  const changed =
    selected &&
    (!current?.is_active ||
      !current.can_purchase ||
      current.is_owned ||
      current.price !== selected.price ||
      current.name !== selected.name ||
      current.description !== selected.description)
  const items = (catalog.data || []).filter((i) => i.is_active && (!category || i.category === category))
  if (sort === "price") items.sort((a, b) => a.price - b.price)
  if (sort === "available") items.sort((a, b) => Number(b.can_purchase) - Number(a.can_purchase))
  return (
    <div className="page shop-page">
      <Head title="Магазин" subtitle="Обменивайте Альфа-коины на награды" />
      <ShopTabs />
      {error && <p role="alert">Не удалось обновить цель. Повторите попытку.</p>}
      <div className="shop-toolbar">
        <select aria-label="Сортировка" value={sort} onChange={(e) => order(e.target.value)}>
          <option value="price">Сначала дешёвые</option>
          <option value="available">Сначала доступные</option>
        </select>
        <select aria-label="Категория" value={category} onChange={(e) => filter(e.target.value)}>
          <option value="">Все категории</option>
          {[...new Set(catalog.data?.map((i) => i.category))].map(
            (c) =>
              c && (
                <option key={c} value={c}>
                  {categoryName(c)}
                </option>
              ),
          )}
        </select>
      </div>
      <Loading query={catalog} />
      {catalog.data && !items.length && <p>В этой категории пока нет наград</p>}
      {rewards && (
        <p className="offer-note">
          <IconInfo width={18} height={18} /> Товары открываются после выполнения условий. После открытия их
          можно купить за Альфа-коины.
        </p>
      )}
      <div className={rewards ? "merch-grid" : "product-grid"}>
        {items.map((i) => {
          const locked = rewards && (i.progress ?? 0) < (i.required ?? 0)
          const chosen = goal === goalKey(i)
          return (
            <article key={i.id} className="product-card">
              {rewards ? (
                <RewardDetails item={i} locked={locked} />
              ) : (
                <>
                  <ProductArt item={i} rewards={rewards} />
                  <div className="product-copy">
                    <strong>{prose(i.name)}</strong>
                    <p>{prose(i.description)}</p>
                  </div>
                </>
              )}
              <div className="product-price">
                <span>
                  <IconCoin />
                  {coins(i.price)}
                </span>
              </div>
              {!rewards && !i.is_owned && i.price > me.wallet.balance && (
                <p className="product-status bad">Не хватает {coins(i.price - me.wallet.balance)} коинов</p>
              )}
              <button
                disabled={
                  locked || (rewards && !i.stock) || !i.can_purchase || i.is_owned || purchase.isPending
                }
                className="btn btn-red"
                onClick={() => {
                  purchase.reset()
                  select(i)
                }}
              >
                {i.is_owned ? "Куплено" : rewards || i.can_purchase ? "Купить" : "Недоступно"}
              </button>
              {feature("goal") && !i.is_owned && (
                <button
                  className="goal-toggle"
                  disabled={pending}
                  aria-pressed={chosen}
                  aria-label={(chosen ? "Убрать цель — " : "Выбрать цель — ") + i.name}
                  title={chosen ? "Убрать цель" : "Выбрать целью"}
                  onClick={() => change(goal === goalKey(i) ? null : goalKey(i))}
                >
                  <IconTarget aria-hidden="true" />
                </button>
              )}
            </article>
          )
        })}
      </div>
      {selected && (
        <div
          className="modal-back"
          onClick={backdropClick(() => {
            if (!purchase.isPending) select(null)
          })}
        >
          <section className="modal" role="dialog" aria-modal="true">
            <h2>{purchase.data ? "Покупка оформлена" : prose(selected.name)}</h2>
            <p>
              {purchase.data
                ? "Остаток: " + coins(purchase.data.balance)
                : changed
                  ? "Товар изменился или больше недоступен. Закройте окно и проверьте актуальные условия."
                  : "Списать " + coins(selected.price) + " Альфа-коинов?"}
            </p>
            {purchase.data?.delivery_status === "pending" && <p>Заказ ожидает выдачи.</p>}
            {purchase.error && <p role="alert">{purchase.error.message}</p>}
            <div className="modal-actions">
              <button disabled={purchase.isPending} className="btn" onClick={() => select(null)}>
                Закрыть
              </button>
              {!purchase.data && !changed && (
                <button
                  disabled={purchase.isPending || !!catalog.error}
                  className="btn btn-red"
                  onClick={() => purchase.mutate(selected)}
                >
                  Подтвердить
                </button>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
