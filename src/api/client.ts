import { QueryClient, useQuery, useMutation } from "@tanstack/react-query"
import { useSyncExternalStore } from "react"
import type { components } from "./schema"

const unavailable = "Сервер API не найден, обратитесь к техническому администратору"
export type S = components["schemas"]
export const base = (import.meta.env.VITE_API_BASE_URL?.trim() || "/api/v1").replace(/\/+$/, "")
export const cache = new QueryClient({
  defaultOptions: {
    queries: { retry: false, staleTime: 3000, refetchOnWindowFocus: "always", refetchOnReconnect: "always" },
    mutations: { retry: false },
  },
})
// Only a change signal crosses tabs. Each session reloads its own authorized data.
const changes = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("gg.admin:" + base) : null
if (changes)
  changes.onmessage = () => {
    if (current) void cache.invalidateQueries({ refetchType: document.hidden ? "none" : "active" })
  }
if (import.meta.hot) import.meta.hot.dispose(() => changes?.close())

export function adminChanged() {
  void cache.invalidateQueries()
  changes?.postMessage("refresh")
}

type Session = S["TokenResponse"] & { expires: number }
const key = "gg.session:" + base
function restore(): Session | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) || "null")
    if (saved?.access_token && saved.expires > Date.now()) return saved
  } catch {
    /* Ignore an invalid browser cache. */
  }
  sessionStorage.removeItem(key)
  return null
}
let current = restore()
const listeners = new Set<() => void>()
function listen(fn: () => void) {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}
export function useSession() {
  return useSyncExternalStore(listen, () => current)
}
export function save(token: S["TokenResponse"] | null) {
  if (!token || !current) {
    void cache.cancelQueries()
    cache.clear()
    for (const slot of Object.keys(sessionStorage))
      if (slot.startsWith("gg.device:" + base + ":") || slot.startsWith("gg.notices:" + base + ":"))
        sessionStorage.removeItem(slot)
  }
  current = token ? { ...token, expires: Date.now() + token.expires_in * 1000 } : null
  if (current) sessionStorage.setItem(key, JSON.stringify(current))
  else sessionStorage.removeItem(key)
  listeners.forEach((fn) => fn())
}
export async function logout() {
  const id = localStorage.getItem("gg.push")
  if (id) {
    try {
      await (
        await navigator.serviceWorker.getRegistration()
      )?.pushManager
        .getSubscription()
        .then((s) => s?.unsubscribe())
      await api("/me/push-subscriptions/" + id, "DELETE")
      localStorage.removeItem("gg.push")
    } catch {
      /* User can still sign out offline. */
    }
  }
  save(null)
}
export class ApiError extends Error {
  status = 0
  code = ""
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  headers: Record<string, string> = {},
  signal?: AbortSignal,
  binary?: "image/png" | "text/csv",
): Promise<T> {
  const session = current
  const auth =
    session &&
    !headers["X-Device-Key"] &&
    !["/auth/login", "/auth/reset-password", "/auth/forgot-password"].includes(path)
  if (auth) headers.Authorization = "Bearer " + session.access_token
  if (body !== undefined) headers["Content-Type"] = "application/json"
  let r: Response
  try {
    r = await fetch(base + path, {
      method,
      headers,
      body: JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(20000)]) : AbortSignal.timeout(20000),
      cache: "no-store",
      redirect: "error",
    })
  } catch {
    throw new ApiError(unavailable)
  }
  if (r.status === 401 && auth && current === session && path !== "/auth/change-password") save(null)
  if (binary && r.ok) {
    if (!r.headers.get("content-type")?.startsWith(binary)) throw Error("Сервер не вернул запрошенный файл")
    return (await r.blob()) as T
  }
  if (r.status === 204) return undefined as T
  const data = await r.json().catch(() => undefined)
  if (data === undefined || !r.ok || !r.headers.get("content-type")?.includes("json")) {
    const wait = r.headers.get("Retry-After")
    const err = new ApiError(
      data?.error?.message ||
        (r.status === 404 && r.headers.get("content-type")?.includes("text/html") ? unavailable : null) ||
        ([502, 503, 504].includes(r.status) ? unavailable : null) ||
        (Array.isArray(data?.detail)
          ? data.detail
              .map((e: { loc?: string[]; msg: string }) =>
                [e.loc?.slice(1).join("."), e.msg].filter(Boolean).join(" — "),
              )
              .join(". ")
          : typeof data?.detail === "string"
            ? data.detail
            : null) ||
        (r.status === 429 ? "Слишком много запросов." : "API недоступен или вернул неверный ответ."),
    )
    err.status = r.status
    err.code = data?.error?.code || ""
    if (wait) err.message += " Повторите через " + wait + " с."
    throw err
  }
  return data
}
export function useData<T>(path: string, interval?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => api<T>(path, "GET", undefined, {}, signal),
    refetchInterval: (query) => {
      const err = query.state.error
      if (err instanceof ApiError && err.status >= 400 && err.status < 500 && err.status !== 429) return false
      return err ? 60000 : (interval ?? 15000)
    },
  })
}
export function useMe() {
  return useData<S["ProfileResponse"]>("/me")
}
export function useAction<T, R>(fn: (input: T) => Promise<R>) {
  return useMutation({ mutationFn: fn, onSuccess: () => cache.invalidateQueries() })
}
// Keep the same operation ID when a response was lost, even after reloading.
export async function pay<T>(uid: number, path: string, body: object, scope = "") {
  const slot = "gg.payment." + base + ":" + uid + path + JSON.stringify(body) + scope
  const id =
    sessionStorage.getItem(slot) ||
    Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("")
  sessionStorage.setItem(slot, id)
  try {
    const result = await api<T>(path, "POST", body, { "Idempotency-Key": id })
    sessionStorage.removeItem(slot)
    return result
  } catch (e) {
    if (e instanceof ApiError && e.status >= 400 && e.status < 500 && ![408, 429].includes(e.status))
      sessionStorage.removeItem(slot)
    throw e
  }
}
export const coins = (n: number) => n.toLocaleString("ru-RU")
export const date = (s: string, zone?: string) =>
  new Date(s).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short", timeZone: zone })

export function useVisit() {
  return useData<{ items: S["OfficeVisitResponse"][] }>("/me/office-visits?limit=1&offset=0")
}

export function currentVisit(v?: S["OfficeVisitResponse"]) {
  if (!v) return
  const day = (at: Date) => at.toLocaleDateString("sv-SE", { timeZone: v.office.timezone })
  return day(new Date(v.check_in_at)) === day(new Date()) ? v : undefined
}

const enabled = new Set((import.meta.env.VITE_FEATURES || "").split(",").map((s: string) => s.trim()))
export function feature(
  name: "goal" | "photo" | "statistics" | "merch" | "ranking" | "inventory" | "analytics" | "manualEntry",
) {
  return enabled.has(name)
}
