import { useContext } from "react"
import { NoticeContext } from "../components/noticeContext"
import { useLayoutEffect, useState } from "react"
import { feature } from "../api/client"
import { useLocation, NavLink, Outlet, Link } from "react-router-dom"
import {
  IconLogout,
  IconPanel,
  IconHome,
  IconBag,
  IconUser,
  IconQr,
  IconBell,
  IconTrophy,
  IconCoin,
} from "../icons"
import { currentVisit, useMe, useVisit, coins, logout, useData } from "../api/client"
const links = [
  ["/", "Главная", IconHome],
  ["/shop", "Магазин", IconBag],
  ["/scan", "Сканировать QR", IconQr],
  ["/profile", "Профиль", IconUser],
] as const
export function Spinner() {
  return <span className="loading-spinner" role="status" aria-label="Загрузка" />
}
export function Loading({
  query,
}: {
  query: { error: Error | null; isPending: boolean; refetch: () => unknown }
}) {
  if (query.error)
    return (
      <p role="alert" className="wheel-alert">
        {query.error.message}{" "}
        <button className="btn btn-ghost" onClick={() => query.refetch()}>
          Повторить
        </button>
      </p>
    )
  return query.isPending ? <Spinner /> : null
}
export function LogoutButton() {
  const [pending, setPending] = useState(false)
  return (
    <button
      className="logout-action"
      type="button"
      aria-label="Выйти из аккаунта"
      title="Выйти из аккаунта"
      disabled={pending}
      onClick={async () => {
        setPending(true)
        try {
          await logout()
        } finally {
          setPending(false)
        }
      }}
    >
      <IconLogout aria-hidden="true" />
    </button>
  )
}
export function Avatar() {
  const m = useMe().data!
  const equipped = m.equipped_items ?? []
  const image = (pattern: RegExp) => equipped.find((i) => pattern.test(i.slot || ""))?.image_url
  const src = image(/аватар|avatar/i) || m.avatar_url
  const bg = image(/фон|background/i),
    badge = image(/значок|badge|sticker/i),
    frame = image(/рамк|frame/i)
  return (
    <span className="avatar user-picture">
      {bg && <img className="photo-bg" src={bg} alt="" />}
      {src ? (
        <img className="photo-main" src={src} alt="" />
      ) : (
        (m.first_name[0] + m.last_name[0]).toUpperCase()
      )}
      {frame && <img className="photo-frame" src={frame} alt="" />}
      {badge && <img className="photo-badge" src={badge} alt="" />}
    </span>
  )
}

export function Head({ title, subtitle }: { title: string; subtitle?: string }) {
  const openNotices = useContext(NoticeContext)
  const me = useMe(),
    visit = useVisit(),
    notices = useData<{ id: number }[]>("/me/notifications")
  return (
    <header className="profile-top">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      <div className="profile-tools">
        <span className="office-pill" style={{ visibility: visit.data ? "visible" : "hidden" }}>
          {currentVisit(visit.data?.items[0])?.status === "open" ? "В офисе" : "Вне офиса"}
        </span>
        <Link className="coin-pill" to="/activity">
          <IconCoin />
          {coins(me.data!.wallet.balance)}
        </Link>
        <button
          className="icon-btn"
          aria-haspopup="dialog"
          onClick={() => openNotices(false)}
          aria-label="Уведомления"
        >
          <IconBell />
          {!!notices.data?.length && <b className="bell-count">{notices.data.length}</b>}
        </button>
      </div>
    </header>
  )
}
export function Layout() {
  const me = useMe(),
    m = me.data!
  const { pathname } = useLocation()
  const section = pathname === "/profile-customization" ? "/profile" : pathname
  useLayoutEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" })
  }, [section])
  function navigation(mobile: boolean) {
    return (
      <nav aria-label="Разделы" className={mobile ? "tabbar" : "side-nav"}>
        {links.map(([to, label, Icon]) => (
          <NavLink
            key={to}
            to={to}
            aria-label={label}
            className={({ isActive }) => {
              const active =
                isActive ||
                (to === "/" && pathname === "/activity") ||
                (to === "/profile" && ["/my-avatar", "/profile-customization"].includes(pathname)) ||
                (to === "/shop" && ["/shop-wheel", "/achievements"].includes(pathname)) ||
                (to === "/scan" && pathname.startsWith("/ar/"))
              return (mobile ? "tab" : "nav-link") + (active ? " active" : "")
            }}
          >
            <Icon />
            <span>{label}</span>
          </NavLink>
        ))}
        {feature("ranking") && (
          <NavLink className={mobile ? "tab" : "nav-link"} to="/leaderboard">
            <IconTrophy aria-hidden="true" />
            <span>{mobile ? "Лидеры" : "Таблица лидеров"}</span>
          </NavLink>
        )}
        {!mobile && ["manager", "admin"].includes(m.role) && (
          <NavLink className="nav-link" to="/admin">
            <IconPanel aria-hidden="true" />
            Панель
          </NavLink>
        )}
      </nav>
    )
  }
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <img src="/design/brand.png" width="36" height="36" alt="" />
          AR Game
        </div>
        {navigation(false)}
        <div className="account-menu">
          <Link className="side-user" to="/profile" title={m.full_name}>
            <Avatar />
            <div>
              <strong>
                {m.first_name} {m.last_name}
              </strong>
              <span>{m.department?.name}</span>
            </div>
          </Link>
          <LogoutButton />
        </div>
      </aside>
      <main className="workspace">
        <Loading query={me} />
        <Outlet />
      </main>
      {navigation(true)}
    </div>
  )
}
