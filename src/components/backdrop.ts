import type { MouseEvent } from "react"

// Native dialog backdrops report the dialog itself as the click target.
export function backdropClick(close?: () => void) {
  return (event: MouseEvent<HTMLElement>) => {
    const el = event.currentTarget
    if (event.button !== 0 || event.target !== el) return
    if (el instanceof HTMLDialogElement) {
      const box = el.getBoundingClientRect()
      if (
        event.clientX >= box.left &&
        event.clientX <= box.right &&
        event.clientY >= box.top &&
        event.clientY <= box.bottom
      )
        return
    }
    event.stopPropagation()
    if (close) close()
    else if (el instanceof HTMLDialogElement) el.close()
  }
}
