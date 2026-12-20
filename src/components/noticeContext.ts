import { createContext } from "react"
export const NoticeContext = createContext<(reminders: boolean) => void>(() => {})
