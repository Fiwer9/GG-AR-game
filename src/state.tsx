import { useMemo, useState, type ReactNode } from "react"
import {
  cosmetics,
  purchases as initialPurchases,
  user,
  type OfficeStatus,
  type Purchase,
} from "./data/mock"

import { StateContext, type AppState, type AvatarLook, type GoalState } from "./context"

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [photoUrl, setPhotoUrl] = useState<string | null>(null)
  const [equippedId, setEquippedId] = useState("cat")
  const [transactions, setTransactions] = useState<AppState["transactions"]>([])
  const [balance, setBalance] = useState(user.coins)
  const [goal, setGoal] = useState<GoalState | null>({
    title: "Парковочное место",
    price: 2500,
  })
  const [purchases, setPurchases] = useState<Purchase[]>(initialPurchases)
  const [ownedIds, setOwnedIds] = useState<string[]>([
    ...cosmetics.filter((item) => item.owned).map((item) => item.id),
    "bg-dawn",
  ])
  const [office, setOffice] = useState<OfficeStatus>("in")
  const [attemptsLeft, setAttemptsLeft] = useState(3)
  const [spinsUsed, setSpinsUsed] = useState(0)
  const [avatar, setAvatarState] = useState<AvatarLook>({
    gender: "female",
    hair: "blond",
    clothes: "hoodie",
  })

  const value = useMemo<AppState>(() => {
    const equipped = cosmetics.find((item) => item.id === equippedId)
    function record(amount: number, title: string) {
      setBalance((current) => current + amount)
      setTransactions((list) => [{ title, amount }, ...list])
    }
    return {
      transactions,
      photoUrl,
      setPhotoUrl,
      equippedId,
      equip: (id: string) => {
        if (ownedIds.includes(id)) setEquippedId(id)
      },
      equippedTitle: equipped?.title ?? "Кепка",
      balance,
      goal,
      setGoal,
      clearGoal: () => setGoal(null),
      purchases,
      ownedIds,
      buy: (item) => {
        if (item.locked) return "locked"
        if (ownedIds.includes(item.id)) return "owned"
        if (balance < item.price) return "low"
        record(-item.price, item.title)
        setOwnedIds((ids) => [...ids, item.id])
        setPurchases((list) => [
          {
            id: `${item.id}-${list.length}`,
            title: item.title,
            received: "Получено сегодня",
            source: "Покупка",
            tone: "pink",
            icon: item.icon,
          },
          ...list,
        ])
        return "ok"
      },
      office,
      setOffice,
      attemptsLeft,
      spinsUsed,
      spendAttempt: () => {
        setAttemptsLeft((current) => Math.max(0, current - 1))
        setSpinsUsed((current) => current + 1)
      },
      refundSpin: () => {
        setAttemptsLeft((current) => current + 1)
        setSpinsUsed((current) => Math.max(0, current - 1))
      },
      addCoins: (amount) => record(amount, amount < 0 ? "Колесо фортуны" : "Начисление коинов"),
      avatar,
      setAvatar: (patch) => setAvatarState((current) => ({ ...current, ...patch })),
    }
  }, [transactions, attemptsLeft, avatar, balance, equippedId, goal, office, ownedIds, photoUrl, purchases, spinsUsed])

  return <StateContext.Provider value={value}>{children}</StateContext.Provider>
}
