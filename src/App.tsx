import { NoticeContext } from "./components/noticeContext"
import { OfficeDisplay } from "./pages/OfficeDisplay"
import { TeamPage } from "./pages/TeamPage"
import { lazy, Suspense, useEffect, useState } from "react"
import { QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter, Routes, Route, Navigate, useLocation, useNavigate } from "react-router-dom"
import { feature, api, cache, save, useSession, useMe, type S, logout } from "./api/client"
import { Layout, Loading, Spinner } from "./components/Layout"
import { AuthPage } from "./pages/AuthPage"
import { AvatarPage } from "./pages/AvatarPage"
import { LeaderboardPage } from "./pages/LeaderboardPage"
import { HomePage } from "./pages/HomePage"
import { ShopPage } from "./pages/ShopPage"
import { ProfilePage, History, Notifications } from "./pages/ProfilePage"
import { WheelPage } from "./pages/WheelPage"
import { ArPage, ScanPage } from "./pages/ArPage"

const Console = lazy(() => import("./admin/Console"))
function Private() {
  const navigate = useNavigate()
  const [panel, show] = useState<{ page: string; reminders: boolean }>()

  const me = useMe(),
    location = useLocation()
  if (panel && panel.page !== location.key) show(undefined)
  if (!me.data)
    return (
      <main className="auth-screen">
        {me.error ? (
          <section className="card">
            <Loading query={me} />
            <button className="btn" onClick={() => void logout()}>
              Выйти
            </button>
          </section>
        ) : (
          <Spinner />
        )}
      </main>
    )
  if (!me.data.ar_avatar) return <AvatarPage initial />
  return (
    <NoticeContext.Provider value={(reminders) => show({ page: location.key, reminders })}>
      <Routes>
        <Route element={<Layout />}>
          {["manager", "admin"].includes(me.data.role) && (
            <Route
              path="admin/*"
              element={
                <Suspense fallback={<Spinner />}>
                  <Console key={me.data.role} />
                </Suspense>
              }
            />
          )}
          {feature("ranking") && <Route path="leaderboard" element={<LeaderboardPage />} />}
          {["manager", "admin"].includes(me.data.role) && <Route path="team" element={<TeamPage />} />}
          <Route index element={<HomePage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="profile-customization" element={<ProfilePage customize />} />
          <Route path="my-avatar" element={<><ProfilePage /><AvatarPage /></>} />
          <Route path="shop" element={<ShopPage />} />
          {feature("merch") && <Route path="achievements" element={<ShopPage rewards />} />}
          <Route path="shop-wheel" element={<WheelPage />} />
          <Route path="wheel" element={<Navigate to="/shop-wheel" replace />} />
          <Route path="activity" element={<History />} />
          <Route path="notifications" element={<HomePage />} />
          <Route path="scan/:pointId?" element={<ScanPage />} />
          <Route path="ar/:id" element={<ArPage key={location.pathname} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      {(panel !== undefined || location.pathname === "/notifications") && (
        <Notifications
          reminders={panel?.reminders ?? false}
          close={() => {
            show(undefined)
            if (location.pathname === "/notifications") navigate("/", { replace: true })
          }}
        />
      )}
    </NoticeContext.Provider>
  )
}
function Gate() {
  const session = useSession()
  const { pathname } = useLocation()
  useEffect(() => {
    if (!session) return
    let active = true
    const expires = setTimeout(
      () => {
        if (active) save(null)
      },
      Math.max(0, session.expires - Date.now()),
    )
    const timer = setTimeout(
      async () => {
        if (session.must_change_password) return
        try {
          const t = await api<S["TokenResponse"]>("/auth/refresh", "POST")
          if (active) save(t)
        } catch {
          /* expire at the original deadline */
        }
      },
      Math.max(1000, session.expires - Date.now() - Math.min(60000, session.expires_in * 500)),
    )
    return () => {
      active = false
      clearTimeout(timer)
      clearTimeout(expires)
    }
  }, [session])
  if (!session || session.must_change_password)
    return <AuthPage key={pathname + !!session} change={!!session} />
  return <Private />
}
export default function App() {
  return (
    <QueryClientProvider client={cache}>
      <BrowserRouter>
        <Routes>
          <Route path="office-display" element={<OfficeDisplay />} />
          <Route path="*" element={<Gate />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
