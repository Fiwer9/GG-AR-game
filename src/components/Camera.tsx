import { type RefObject, useEffect, useRef, useState } from "react"

import { Link } from "react-router-dom"

type Props = {
  reticle?: RefObject<HTMLDivElement | null>
  scan?: (code: string) => void
  onActive?: (active: boolean) => void
}
export function Camera({ scan, onActive, reticle }: Props) {
  const video = useRef<HTMLVideoElement>(null)
  const [error, fail] = useState(""),
    [attempt, retry] = useState(0),
    [paused, pause] = useState(document.hidden)
  const [reloadRequired, setReloadRequired] = useState(false)
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    const change = () => pause(document.hidden)
    document.addEventListener("visibilitychange", change)
    return () => document.removeEventListener("visibilitychange", change)
  }, [])
  useEffect(() => {
    if (paused) return
    let stream: MediaStream | undefined,
      closed = false
    const el = video.current!
    function stop() {
      stream?.getTracks().forEach((t) => t.stop())
      el.srcObject = null
      setPlaying(false)
      onActive?.(false)
    }
    function lost() {
      if (!closed) {
        stop()
        fail("Камера отключилась. Подключите её снова, чтобы продолжить.")
      }
    }
    async function start() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw Error()
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        })
        if (closed) {
          stream.getTracks().forEach((t) => t.stop())
          return
        }
        const track = stream.getVideoTracks()[0]
        track.addEventListener("ended", lost, { once: true })
        el.srcObject = stream
        await el.play()
        if (!closed && track.readyState === "live") {
          setPlaying(true)
          onActive?.(true)
        }
      } catch (e) {
        if (closed) return
        stop()
        fail(
          !window.isSecureContext
            ? "Для камеры нужен HTTPS."
            : e instanceof DOMException && e.name === "NotAllowedError"
              ? "Разрешите доступ к камере в настройках сайта и попробуйте снова."
              : "Камера недоступна. Закройте другие приложения, использующие камеру.",
        )
      }
    }
    queueMicrotask(() => {
      if (!closed) {
        fail("")
        void start()
      }
    })
    return () => {
      closed = true
      stop()
    }
  }, [attempt, paused, onActive])
  const handler = useRef(scan)
  useEffect(() => {
    handler.current = scan
  }, [scan])
  const scanning = !!scan
  useEffect(() => {
    if (!playing || !scanning) return
    let cancelled = false,
      timer = 0
    const el = video.current!
    async function read() {
      const { decodeQr } = await import("../qr")
      const canvas = document.createElement("canvas"),
        ctx = canvas.getContext("2d", { willReadFrequently: true })!
      let attempts = 0
      async function frame() {
        if (cancelled) return
        try {
          if (el.readyState >= 2 && el.videoWidth) {
            const view = el.getBoundingClientRect()
            const box = reticle?.current?.getBoundingClientRect()
            // Map the visible guide back into the camera frame (object-fit: cover).
            const scale = Math.max(view.width / el.videoWidth, view.height / el.videoHeight)
            const limit = Math.min(el.videoWidth, el.videoHeight)
            const focused = box && scale && ++attempts % 3 !== 0
            const side = focused ? Math.min(limit, (box.width * 1.4) / scale) : limit
            const top =
              (el.videoHeight - side) / 2 +
              (focused ? (box.top + box.height / 2 - view.top - view.height / 2) / scale : 0)
            const size = Math.min(800, Math.round(side))
            if (canvas.width !== size || canvas.height !== size) canvas.width = canvas.height = size
            ctx.drawImage(
              el,
              (el.videoWidth - side) / 2,
              Math.max(0, Math.min(top, el.videoHeight - side)),
              side,
              side,
              0,
              0,
              size,
              size,
            )
            const code = await decodeQr(ctx.getImageData(0, 0, size, size))
            if (cancelled) return
            if (code && handler.current) {
              handler.current(code)
              return
            }
          }
          timer = window.setTimeout(frame, 180)
        } catch {
          if (!cancelled) fail("Не удалось прочитать изображение. Перезапустите камеру.")
        }
      }
      frame()
    }
    void read().catch(() => {
      if (cancelled) return
      setReloadRequired(true)
      fail("Не удалось загрузить сканер. Обновите страницу и попробуйте снова.")
    })
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [playing, scanning, reticle])
  return (
    <>
      <video ref={video} playsInline muted autoPlay aria-label="Камера" />
      {error && (
        <div role="alert" className="camera-error">
          {error}
          <button
            className="btn btn-red"
            onClick={() => (reloadRequired ? window.location.reload() : retry(attempt + 1))}
          >
            {reloadRequired ? "Обновить страницу" : "Повторить"}
          </button>
          <Link className="btn" to="/">
            Закрыть
          </Link>
        </div>
      )}
    </>
  )
}
