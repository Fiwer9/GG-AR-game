import { useState } from "react"
import { portrait, type Look, type Pose } from "../character"
export function Character({ look, pose = "idle" }: { look: Look; pose?: Pose }) {
  const [attempt, retry] = useState(0),
    [failed, fail] = useState("")
  const src = portrait(look, pose)
  if (src === failed)
    return (
      <button
        className="btn btn-ghost"
        onClick={() => {
          fail("")
          retry(attempt + 1)
        }}
      >
        Загрузить персонажа снова
      </button>
    )
  return (
    <img
      decoding="async"
      key={src + attempt}
      className={"character-art pose-" + pose}
      src={src}
      onError={() => fail(src)}
      alt={
        (look.character === "female" ? "Женский" : "Мужской") +
        " персонаж · " +
        (look.face === 1 ? "тёмные" : "светлые") +
        " волосы · комплект " +
        look.outfit
      }
    />
  )
}
