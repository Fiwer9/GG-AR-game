import { createContext, useContext } from "react"
import type { OfficeStatus, Purchase } from "./data/mock"

export type GoalState = {
  title: string
  price: number
}

export type AvatarLook = {
  gender: "male" | "female"
  hair: "brown" | "blond"
  clothes: "shirt" | "hoodie"
}

type BuyResult = "ok" | "low" | "locked" | "owned"

export type AppState = {
  photoUrl: string | null
  setPhotoUrl: (url: string | null) => void
  equippedId: string
  equip: (id: string) => void
  equippedTitle: string
  transactions: { title: string; amount: number }[]
  balance: number
  goal: GoalState | null
  setGoal: (goal: GoalState) => void
  clearGoal: () => void
  purchases: Purchase[]
  ownedIds: string[]
  buy: (item: { id: string; title: string; price: number; icon: Purchase["icon"]; locked?: boolean }) => BuyResult
  office: OfficeStatus
  setOffice: (office: OfficeStatus) => void
  attemptsLeft: number
  spinsUsed: number
  spendAttempt: () => void
  refundSpin: () => void
  addCoins: (amount: number) => void
  avatar: AvatarLook
  setAvatar: (patch: Partial<AvatarLook>) => void
}

export const StateContext = createContext<AppState | null>(null)

export function useAppState() {
  const value = useContext(StateContext)
  if (!value) throw new Error("AppStateProvider is missing")
  return value
}
