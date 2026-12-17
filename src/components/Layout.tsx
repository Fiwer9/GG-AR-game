import { NavLink, Outlet, useLocation } from "react-router-dom"
import { user } from "../data/mock"
import { IconBag, IconHome, IconTrophy, IconUser, IconQr } from "../icons"
import { useAppState } from "../context"

const links = [
  { to: "/", label: "Главная", icon: IconHome, end: true, key: "home" },
  { to: "/shop", label: "Магазин", icon: IconBag, end: false, key: "shop" },
  { to: "/leaderboard", label: "Таблица лидеров", icon: IconTrophy, end: false, key: "board" },
  { to: "/profile", label: "Профиль", icon: IconUser, end: false, key: "profile" },
]

export function Layout() {
  const { photoUrl, office } = useAppState()
  const homePath = office === "away" ? "/main-not-in-office" : office === "left" ? "/main-leaved-office" : "/"
  const mobileLinks = [...links.slice(0,2), {to: "/scan/coffee", key: "scan", icon: IconQr, label: "Сканировать QR", end: false}, ...links.slice(2)]
  const location = useLocation()
  const homeActive =
    location.pathname === "/" ||
    location.pathname === "/main-not-in-office" ||
    location.pathname === "/main-leaved-office"
  const profileActive =
    location.pathname.startsWith("/profile") ||
    location.pathname === "/my-avatar" ||
    location.pathname === "/create-avatar"
  const shopActive = location.pathname === "/shop" || location.pathname === "/shop-achievements"
  const wheelActive = location.pathname.startsWith("/shop-wheel")
  const boardActive = location.pathname.startsWith("/leaderboard")

  function isLinkActive(key: string) {
    if (key === "home") return homeActive
    if (key === "profile") return profileActive
    if (key === "shop") return shopActive || wheelActive
    if (key === "scan") return /^\/(scan\/|ar-)/.test(location.pathname)
    return boardActive
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <img width="36" height="36" src="/design/brand.png" alt="" />
          <span>AR Game</span>
        </div>
        <nav className="side-nav" aria-label="Разделы">
          {links.map((link) => {
            const Icon = link.icon
            return (
              <NavLink
                key={link.to}
                to={link.key === "home" ? homePath : link.to}
                end={link.end}
                className={() => (isLinkActive(link.key) ? "nav-link active" : "nav-link")}
              >
                <Icon />
                <span>{link.label}</span>
              </NavLink>
            )
          })}
        </nav>
        <details className="account-menu"><summary className="side-user">
          <Avatar photoUrl={photoUrl} size="sm" />
          <div>
            <strong>{user.shortName}</strong>
            <span>{user.role}</span>
          </div>
        </summary><NavLink to="/auth-2">Выйти</NavLink></details>
      </aside>
      <div className="workspace">
        <Outlet />
      </div>
      <nav className="tabbar" aria-label="Разделы">
        {mobileLinks.map((link) => {
          const Icon = link.icon
          return (
            <NavLink
              key={link.to}
              to={link.key === "home" ? homePath : link.to}
              end={link.end}
              className={() => (isLinkActive(link.key) ? "tab active" : "tab")}
            >
              <Icon />
              <span>{link.key === "board" ? "Лидеры" : link.label}</span>
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}

export function Avatar({ photoUrl, size }: { photoUrl: string | null; size: "sm" | "lg" }) {
  return (
    <span className={size === "lg" ? "avatar avatar-lg" : "avatar"}>
      {photoUrl ? <img src={photoUrl} alt="" /> : user.initials}
    </span>
  )
}
