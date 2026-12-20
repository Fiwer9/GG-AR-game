import { useEffect, useRef, useState } from "react"
import { QRCodeCanvas } from "qrcode.react"
import { api, ApiError } from "../api/client"

type Code = { qr_code: string; server_time: string; refresh_at: string; expires_at: string }

export function DeviceQr({
  initialKey = "",
  office = false,
  deviceId,
}: {
  initialKey?: string
  office?: boolean
  deviceId?: number
}) {
  const [key, setKey] = useState(initialKey)
  const [current, show] = useState<{ value: string; until: number }>()
  const [error, fail] = useState("")
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    let timer: number, expiry: number
    async function refresh() {
      const began = Date.now()
      try {
        const r = await api<Code>("/devices/qr", "GET", undefined, { "X-Device-Key": key }, controller.signal)
        if (controller.signal.aborted) return
        if (deviceId != null && !r.qr_code?.startsWith("GGAR1." + deviceId + "."))
          throw Error("Ключ не соответствует устройству.")
        const server = Date.parse(r.server_time)
        const until = began + Date.parse(r.expires_at) - server
        const next = began + Date.parse(r.refresh_at) - server
        const now = Date.now()
        if (!r.qr_code || !(until > now) || !Number.isFinite(next))
          throw Error("Не удалось получить актуальный QR-код")
        show({ value: r.qr_code, until })
        fail("")
        clearTimeout(expiry)
        expiry = window.setTimeout(() => show(undefined), until - now)
        timer = window.setTimeout(refresh, Math.max(1000, Math.min(next, until) - now))
      } catch (err) {
        if (controller.signal.aborted) return
        fail((err as Error).message)
        show(undefined)
        if (!(err instanceof ApiError && [401, 403].includes(err.status)))
          timer = window.setTimeout(refresh, 10000)
      }
    }
    void refresh()
    return () => {
      controller.abort()
      clearTimeout(timer)
      clearTimeout(expiry)
    }
  }, [key, deviceId])

  function download() {
    if (!current || !canvas.current || current.until <= Date.now()) return
    const link = document.createElement("a")
    link.href = canvas.current.toDataURL("image/png")
    link.download = "office-qr-" + new Date(current.until).toISOString().replaceAll(":", "-") + ".png"
    link.click()
  }

  if (!key)
    return (
      <form
        className="auth-card device-key"
        onSubmit={(e) => {
          e.preventDefault()
          setKey(String(new FormData(e.currentTarget).get("key")).trim())
        }}
      >
        <label>
          Ключ устройства
          <input name="key" type="password" autoComplete="off" pattern=".*\S.*" required />
        </label>
        <button className="btn btn-red">Показать QR</button>
      </form>
    )
  return (
    <div className="device-qr">
      {current ? (
        <>
          <QRCodeCanvas
            ref={canvas}
            value={current.value}
            size={1024}
            marginSize={4}
            style={{ width: "min(100%, 56dvh)", height: "auto" }}
            title="QR-код посещения офиса"
          />
          {!office && (
            <>
              <small>
                Код действует до {new Date(current.until).toLocaleTimeString("ru-RU")}. На экране он
                обновляется автоматически, в PNG — нет.
              </small>
              <button className="btn btn-red" onClick={download}>
                Скачать QR в PNG
              </button>
            </>
          )}
        </>
      ) : (
        <p role={error ? "alert" : "status"}>{error || "Получаем код…"}</p>
      )}
      {!initialKey && (
        <button
          className={office ? "round-close" : "btn"}
          aria-label={office ? "Закрыть QR-код" : undefined}
          onClick={() => {
            setKey("")
            show(undefined)
            fail("")
          }}
        >
          {office ? "×" : error ? "Изменить ключ" : "Отключить экран"}
        </button>
      )}
    </div>
  )
}

export function OfficeDisplay() {
  return (
    <main className="auth-screen">
      <section className="card office-display">
        <h1>Вход и выход из офиса</h1>
        <DeviceQr office />
      </section>
    </main>
  )
}
