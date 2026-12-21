import { useEffect, useRef } from "react"
import { backdropClick } from "../components/backdrop"
export function Card({
  close,
  title,
  children,
}: {
  close: () => void
  title: string
  children: React.ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      onClick={backdropClick(close)}
      className="panel-dialog record-card"
      aria-label={title}
      ref={ref}
      onCancel={(e) => {
        if (e.target !== e.currentTarget) return
        e.stopPropagation()
        e.preventDefault()
        close()
      }}
    >
      <header>
        <h2>{title}</h2>
        <button type="button" className="btn" aria-label="Закрыть карточку" onClick={close}>
          ✕
        </button>
      </header>
      {children}
    </dialog>
  )
}
