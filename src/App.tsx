import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { Layout } from "./components/Layout"
import { homeAway, homeInOffice, homeLeft } from "./data/mock"
import { ArPage } from "./pages/ArPage"
import { AuthPage } from "./pages/AuthPage"
import { CreateAvatarPage, MyAvatarPage } from "./pages/AvatarPage"
import { HomePage } from "./pages/HomePage"
import { LeaderboardPage } from "./pages/LeaderboardPage"
import { ProfilePage } from "./pages/ProfilePage"
import { ShopPage } from "./pages/ShopPage"
import { ScanPage, ActivityPage } from "./pages/StubPage"
import { WheelPage } from "./pages/WheelPage"
import { AppStateProvider } from "./state"

export default function App() {
  return (
    <AppStateProvider>
      <BrowserRouter>
        <Routes>
          <Route path="auth" element={<AuthPage mode="register" />} />
          <Route path="auth-2" element={<AuthPage mode="login" />} />
          <Route element={<Layout />}>
            <Route index element={<HomePage data={homeInOffice} office="in" />} />
            <Route path="main-not-in-office" element={<HomePage data={homeAway} office="away" />} />
            <Route path="main-leaved-office" element={<HomePage data={homeLeft} office="left" />} />
            <Route path="profile" element={<ProfilePage tab="purchases" />} />
            <Route path="profile-customization" element={<ProfilePage tab="customize" />} />
            <Route path="my-avatar" element={<><ProfilePage tab="purchases" /><MyAvatarPage /></>} />
            <Route path="create-avatar" element={<CreateAvatarPage />} />
            <Route path="scan/:pointId" element={<ScanPage />} />
            <Route path="shop" element={<ShopPage key="catalog" mode="catalog" />} />
            <Route path="shop-achievements" element={<ShopPage key="offers" mode="offers" />} />
            <Route path="shop-wheel" element={<WheelPage key="play" mode="play" />} />
            <Route path="shop-wheel-after-spin" element={<WheelPage key="after" mode="after" />} />
            <Route path="shop-wheel-not-enough" element={<WheelPage key="broke" mode="broke" />} />
            <Route path="shop-wheel-not-in-office" element={<WheelPage key="away" mode="away" />} />
            <Route path="wheel" element={<Navigate to="/shop-wheel" replace />} />
            <Route path="leaderboard" element={<LeaderboardPage />} />
            <Route path="ar-question" element={<ArPage mode="question" />} />
            <Route path="ar-blitz" element={<ArPage mode="blitz" />} />
            <Route path="ar-special" element={<ArPage mode="special" />} />
            <Route path="ar-route" element={<ArPage mode="route" />} />
            <Route path="activity" element={<ActivityPage />} />
            <Route path="notifications" element={<ActivityPage notifications />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppStateProvider>
  )
}
