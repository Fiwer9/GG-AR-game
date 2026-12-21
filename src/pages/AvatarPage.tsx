import { backdropClick } from "../components/backdrop"
import { useState, useRef, useEffect } from "react"
import { useNavigate } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { api, cache, useMe, type S, logout } from "../api/client"
import { Character } from "../components/Character"
import { portrait, type Look } from "../character"

export function AvatarPage({ initial = false }: { initial?: boolean }) {
  const me = useMe().data!,
    go = useNavigate()
  const [look, set] = useState<Look>(
    (me.ar_avatar as Look | null) ?? { character: "male", face: 1, outfit: 1 },
  )
  function close() {
    go("/profile", { replace: true, state: { welcome: initial } })
  }
  const save = useMutation({
    mutationFn: (next: Look) =>
      initial
        ? api<Look>("/me/ar-avatar", "POST", next)
        : api<Look>("/me/ar-avatar", "PATCH", { face: next.face, outfit: next.outfit }),
    onSuccess: (avatar) => {
      cache.setQueryData<S["ProfileResponse"]>(["/me"], (m) => m && { ...m, ar_avatar: avatar })
      set(avatar)
      if (initial) close()
    },
    onError: () => {
      if (!initial) set(me.ar_avatar as Look)
      if (initial) void cache.invalidateQueries({ queryKey: ["/me"] })
    },
  })
  const modal = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = modal.current
    el?.showModal()
    return () => el?.close()
  }, [])
  const female = look.character === "female"
  const labels = {
    face: female ? ["Брюнетка / Серые", "Блондинка / Зелёные"] : ["Брюнет / Серые", "Блондин / Зелёные"],
    outfit: female ? ["Худи", "Юбка"] : ["Футболка", "Худи"],
  }
  function choose(next: Look) {
    set(next)
    if (!initial) save.mutate(next)
  }
  function dismiss() {
    if (!initial) close()
    else if (window.confirm("Выйти из аккаунта без создания аватара?")) void logout()
  }
  if (!initial)
    return (
      <dialog
        ref={modal}
        className="avatar-card wardrobe"
        aria-labelledby="wardrobe-title"
        onCancel={(e) => {
          e.preventDefault()
          if (!save.isPending) close()
        }}
        onClick={backdropClick(() => {
          if (!save.isPending) close()
        })}
      >
        <header>
          <h1 id="wardrobe-title">Мой аватар</h1>
          <button className="round-close" aria-label="Закрыть" disabled={save.isPending} onClick={close}>
            ×
          </button>
        </header>
        <div className="mirror">
          <Character look={look} />
        </div>
        {(["face", "outfit"] as const).map((key) => (
          <div className="wardrobe-row" key={key}>
            {([1, 2] as const).map((value) => {
              const selected = look[key] === value
              const next = { ...look, [key]: value }
              const title = key === "face" ? "Лицо" : "Одежда"
              return (
                <button
                  key={value}
                  className={"wardrobe-item " + key}
                  aria-pressed={selected}
                  aria-label={title + " · " + labels[key][value - 1]}
                  disabled={save.isPending}
                  onClick={() => {
                    if (!selected) choose(next)
                  }}
                >
                  <span className="wardrobe-preview" aria-hidden="true">
                    <img src={portrait(next)} alt="" />
                  </span>
                  <b>{title}</b>
                  <span className="wardrobe-action">
                    {selected
                      ? save.isPending && save.variables?.[key] !== me.ar_avatar?.[key]
                        ? "Сохранение…"
                        : "✓ Применено"
                      : "Применить"}
                  </span>
                </button>
              )
            })}
          </div>
        ))}
        {save.error && <p role="alert">{save.error.message}</p>}
      </dialog>
    )
  return (
    <div
      className="page avatar-page atelier"
      onClick={backdropClick(() => {
        if (!save.isPending) dismiss()
      })}
    >
      <section className="avatar-card">
        <header>
          <h1>Аватар</h1>
          <button className="round-close" aria-label="Закрыть" disabled={save.isPending} onClick={dismiss}>
            ×
          </button>
        </header>
        <div className="mirror">
          <Character look={look} />
        </div>
        {initial && (
          <fieldset disabled={save.isPending}>
            <legend>Пол</legend>
            <div className="choice-row">
              {(["male", "female"] as const).map((character) => (
                <button
                  key={character}
                  className="choice"
                  aria-pressed={look.character === character}
                  onClick={() => choose({ ...look, character })}
                >
                  {character === "male" ? "Мужской" : "Женский"}
                </button>
              ))}
            </div>
          </fieldset>
        )}
        {(["face", "outfit"] as const).map((key) => (
          <fieldset key={key} disabled={save.isPending}>
            <legend>{key === "face" ? "Волосы и глаза" : "Одежда"}</legend>
            <div className="choice-row">
              {([1, 2] as const).map((value) => {
                const [name, eyes] = labels[key][value - 1].split(" / ")
                return (
                  <button
                    key={value}
                    className={"choice " + key}
                    aria-pressed={look[key] === value}
                    onClick={() => {
                      if (look[key] !== value) choose({ ...look, [key]: value })
                    }}
                  >
                    {name}
                    {eyes && (
                      <>
                        {" "}
                        / <span>{eyes}</span>
                      </>
                    )}
                  </button>
                )
              })}
            </div>
          </fieldset>
        ))}
        {save.error && <p role="alert">{save.error.message}</p>}
        <button className="btn avatar-next" disabled={save.isPending} onClick={() => save.mutate(look)}>
          <span aria-hidden="true">→</span>
          {save.isPending ? "Сохранение…" : "Продолжить"}
        </button>
        <small role="status">После сохранения пол изменить нельзя</small>
      </section>
    </div>
  )
}
