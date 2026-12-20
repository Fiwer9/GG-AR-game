import { useState } from "react"
import { api, useAction } from "../api/client"
export function PushSettings() {
  const [id, set] = useState(localStorage.getItem("gg.push"))
  const toggle = useAction(async () => {
    if (id) {
      await api("/me/push-subscriptions/" + id, "DELETE")
      await (
        await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription()
      )?.unsubscribe()
      localStorage.removeItem("gg.push")
      set(null)
      return
    }
    const { public_key } = await api<{ public_key: string | null }>("/me/push-key")
    if (!public_key) throw Error("Push пока не настроен. Уведомления остаются на сайте.")
    await navigator.serviceWorker.register("/push.js")
    const reg = await navigator.serviceWorker.ready
    const subscription = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: public_key,
    })
    const { endpoint, keys } = subscription.toJSON()
    const result = await api<{ id: number }>("/me/push-subscriptions", "POST", { endpoint, keys })
    localStorage.setItem("gg.push", String(result.id))
    set(String(result.id))
  })

  if (!("serviceWorker" in navigator && "PushManager" in window))
    return (
      <p>
        Напоминания доступны на сайте. На iPhone откройте меню «Поделиться» в Safari, выберите «На экран
        Домой» и запустите приложение с его значка.
      </p>
    )
  return (
    <div>
      <button className="btn btn-ghost" disabled={toggle.isPending} onClick={() => toggle.mutate()}>
        {id ? "Отключить push" : "Включить push"}
      </button>
      {toggle.error && <p role="alert">{toggle.error.message}</p>}
    </div>
  )
}
