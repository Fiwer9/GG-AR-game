import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import type { AvatarLook } from "../context"
import { useAppState } from "../context"

export function CreateAvatarPage() {
  const { setAvatar: saveAvatar } = useAppState()
  const [avatar, update] = useState<AvatarLook>({ gender: "male", hair: "brown", clothes: "shirt" })
  function setAvatar(patch: Partial<AvatarLook>) {
    update(current => ({ ...current, ...patch }))
    saveAvatar({ ...avatar, ...patch })
  }
  const navigate = useNavigate()

  return (
    <div className="page avatar-page">
      <section className="avatar-card">
        <header>
          <h1>Аватар</h1>
          <Link to="/" aria-label="Закрыть">
            ×
          </Link>
        </header>
        <Doll look={avatar} />
        <Choice
          label="Пол"
          value={avatar.gender}
          options={[
            ["male", "Мужской"],
            ["female", "Женский"],
          ]}
          onChange={(gender) => setAvatar({ gender: gender as AvatarLook["gender"] })}
        />
        <Choice
          label="Волосы и глаза"
          value={avatar.hair}
          options={[
            ["brown", "Брюнет / Серые"],
            ["blond", "Блондин / Зелёные"],
          ]}
          onChange={(hair) => setAvatar({ hair: hair as AvatarLook["hair"] })}
        />
        <Choice
          label="Одежда"
          value={avatar.clothes}
          options={[
            ["shirt", "Футболка"],
            ["hoodie", "Худи"],
          ]}
          onChange={(clothes) => setAvatar({ clothes: clothes as AvatarLook["clothes"] })}
        />
        <button className="btn btn-green avatar-next" type="button" onClick={() => { saveAvatar(avatar); navigate("/") }}>
          Продолжить
        </button>
        <p>Выбор сохранится автоматически</p>
      </section>
    </div>
  )
}

export function MyAvatarPage() {
  const { avatar, setAvatar } = useAppState()
  const navigate = useNavigate()
  useEffect(() => {
    function close(e: KeyboardEvent) { if (e.key === "Escape") navigate("/profile") }
    window.addEventListener("keydown", close)
    return () => window.removeEventListener("keydown", close)
  }, [navigate])
  const faces = [
    { hair: "brown" as const, label: "Брюнет / Серые" },
    { hair: "blond" as const, label: "Блондин / Зелёные" },
  ]
  const outfits = [
    { clothes: "hoodie" as const, label: "Худи" },
    { clothes: "shirt" as const, label: "Футболка" },
  ]

  return (
    <div className="page avatar-page">
      <section role="dialog" aria-modal="true" aria-label="Мой аватар" className="avatar-card avatar-card-wide">
        <header>
          <h1>Мой аватар</h1>
          <Link to="/profile" aria-label="Закрыть">
            ×
          </Link>
        </header>
        <Doll look={avatar} />
        <h2>Лицо</h2>
        <div className="avatar-options">
          {faces.map((face) => {
            const active = avatar.hair === face.hair
            return (
              <article key={face.hair}>
                <img src={"/design/" + face.hair + ".png"} alt={face.label} />
                <span>Лицо</span>
                <button
                  aria-pressed={active} className={active ? "btn btn-soft" : "btn btn-red"}
                  type="button"
                  onClick={() => setAvatar({ hair: face.hair })}
                >
                  {active ? "✓ Применено" : "Применить"}
                </button>
              </article>
            )
          })}
        </div>
        <h2>Одежда</h2>
        <div className="avatar-options">
          {outfits.map((outfit) => {
            const active = avatar.clothes === outfit.clothes
            return (
              <article key={outfit.clothes}>
                <img src={outfit.clothes === "shirt" ? "/design/shirt.png" : "/design/purple.png"} alt={outfit.label} />
                <span>Одежда</span>
                <button
                  aria-pressed={active} className={active ? "btn btn-soft" : "btn btn-red"}
                  type="button"
                  onClick={() => setAvatar({ clothes: outfit.clothes })}
                >
                  {active ? "✓ Применено" : "Применить"}
                </button>
              </article>
            )
          })}
        </div>
      </section>
    </div>
  )
}

function Choice({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: [string, string][]
  onChange: (value: string) => void
}) {
  return (
    <fieldset>
      <legend>{label}</legend>
      <div className="choice-row">
        {options.map(([id, title]) => (
          <button key={id} aria-pressed={value === id} className={value === id ? "choice on" : "choice"} type="button" onClick={() => onChange(id)}>
            {value === id ? "✓ " : ""}
            {title}
          </button>
        ))}
      </div>
    </fieldset>
  )
}

function Doll({ look }: { look: AvatarLook }) {
  const image = look.gender === "female" ? "girl" : "boy"
  const alternateHair = look.hair !== (image === "girl" ? "blond" : "brown")
  const alternateOutfit = look.clothes !== (image === "girl" ? "hoodie" : "shirt")
  return (
    <div className="look-preview">
      <img className="character-art" alt={look.gender === "female" ? "Женский аватар" : "Мужской аватар"}
        src={"/design/" + image + ".png"} />
      <div className="look-parts" aria-live="polite">
        {alternateHair && <img src={"/design/" + look.hair + ".png"} alt={look.hair === "brown" ? "Тёмные волосы" : "Светлые волосы"} />}
        {alternateOutfit && <img src={look.clothes === "shirt" ? "/design/shirt.png" : "/design/purple.png"}
          alt={look.clothes === "shirt" ? "Футболка" : "Худи"} />}
      </div>
    </div>
  )
}
